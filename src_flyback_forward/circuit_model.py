"""
Forward & Flyback DC-DC Converter Analytical Models (RMS-Corrected)

Implements two isolated converter topologies:
    1. Forward Converter — energy transferred during switch-ON period,
       requires output inductor and demagnetizing winding.
    2. Flyback Converter — energy stored in transformer during switch-ON,
       released during switch-OFF. No output inductor needed.

Both models use RMS current calculations for accurate loss estimation.

References:
    [1] R. W. Erickson, D. Maksimovic, "Fundamentals of Power Electronics," 3rd ed., Springer, 2020.
    [2] N. Mohan et al., "Power Electronics: Converters, Applications, and Design," Wiley, 2003.
    [3] A. Pressman, K. Billings, T. Morey, "Switching Power Supply Design," 3rd ed., McGraw-Hill, 2009.
"""

import numpy as np


# ============================================================
# Device Parameters
# ============================================================
DEVICE_PARAMS = {
    # MOSFET: typical mid-voltage device (e.g., 150V-rated)
    "Rds_on": 0.05,            # On-resistance (Ohm)
    "Qg": 30e-9,               # Total gate charge (C)
    "Vgs_driver": 10.0,        # Gate driver voltage (V)
    "t_rise": 12e-9,           # Rise time (s)
    "t_fall": 8e-9,            # Fall time (s)
    "Coss": 150e-12,           # Output capacitance (F)

    # Diode (Schottky, output rectifier)
    "Vf": 0.45,                # Forward voltage drop (V)
    "Rd": 0.02,                # Dynamic resistance (Ohm)

    # Demagnetizing diode (forward converter only)
    "Vf_demag": 0.6,           # Demagnetizing diode Vf (V)

    # Inductor parasitic (forward converter output inductor)
    "DCR_per_uH": 0.001,       # DCR scaling (Ohm/µH)
    "DCR_base": 0.025,         # Base DCR (Ohm)

    # Capacitor ESR
    "ESR_per_uF": 0.0005,      # ESR scaling (Ohm·µF)
    "ESR_base": 0.012,         # Base ESR (Ohm)

    # Transformer
    "Rpri_base": 0.08,         # Primary winding resistance base (Ohm)
    "Rsec_base": 0.05,         # Secondary winding resistance base (Ohm)
    "Rpri_per_N": 0.005,       # Resistance scaling per turns-ratio unit
    "Lk_fraction": 0.005,      # Leakage inductance as fraction of magnetizing inductance
}


def compute_inductor_dcr(L_uH):
    """Estimate inductor DCR based on inductance value."""
    return DEVICE_PARAMS["DCR_base"] + DEVICE_PARAMS["DCR_per_uH"] * L_uH


def compute_capacitor_esr(C_uF):
    """Estimate capacitor ESR based on capacitance value."""
    return DEVICE_PARAMS["ESR_base"] + DEVICE_PARAMS["ESR_per_uF"] / max(C_uF, 1.0)


def compute_transformer_resistance(N):
    """Estimate transformer winding resistances based on turns ratio."""
    Rpri = DEVICE_PARAMS["Rpri_base"] + DEVICE_PARAMS["Rpri_per_N"] * N
    Rsec = DEVICE_PARAMS["Rsec_base"] + DEVICE_PARAMS["Rpri_per_N"] / max(N, 0.1)
    return Rpri, Rsec


# ============================================================
# Forward Converter
# ============================================================
class ForwardConverter:
    """
    Analytical model of a single-switch forward DC-DC converter.

    Topology: Vin → MOSFET → Transformer (N1:N2, with N3 demagnetizing winding)
              → Diode rectifier → LC filter → R_load

    The forward converter transfers energy during the MOSFET on-time.
    The demagnetizing winding (N3 = N1) resets the core during off-time,
    limiting the maximum duty cycle to D_max ≈ N1/(N1+N3) = 0.5.

    Parameters
    ----------
    Vin : float — Input voltage (V)
    Vout_target : float — Target output voltage (V)
    N : float — Turns ratio N2/N1 (secondary/primary)
    L : float — Output inductance (H)
    C : float — Output capacitance (F)
    Fsw : float — Switching frequency (Hz)
    R_load : float — Load resistance (Ohm)
    """

    TOPOLOGY = "forward"

    def __init__(self, Vin, Vout_target, N, L, C, Fsw, R_load):
        self.Vin = Vin
        self.Vout_target = Vout_target
        self.N = N              # N2/N1
        self.L = L
        self.C = C
        self.Fsw = Fsw
        self.R_load = R_load

        # Device parameters
        self.Rds_on = DEVICE_PARAMS["Rds_on"]
        self.Vf = DEVICE_PARAMS["Vf"]
        self.Rd = DEVICE_PARAMS["Rd"]
        self.Vf_demag = DEVICE_PARAMS["Vf_demag"]
        self.t_rise = DEVICE_PARAMS["t_rise"]
        self.t_fall = DEVICE_PARAMS["t_fall"]
        self.Coss = DEVICE_PARAMS["Coss"]
        self.Qg = DEVICE_PARAMS["Qg"]
        self.Vgs_driver = DEVICE_PARAMS["Vgs_driver"]

        # Parasitic parameters
        L_uH = L * 1e6
        C_uF = C * 1e6
        self.DCR = compute_inductor_dcr(L_uH)
        self.ESR = compute_capacitor_esr(C_uF)
        self.Rpri, self.Rsec = compute_transformer_resistance(N)

        # Leakage inductance
        # For forward converter, Lk is typically 1~5µH for well-designed transformers.
        # It depends mainly on winding geometry and coupling quality, not on L or N.
        self.Lk = 2e-6  # 2µH typical leakage inductance

        # D_max for forward converter with N3=N1 demagnetizing winding
        self.D_max = 0.48  # slightly below 0.5 for safety margin

    # ----------------------------------------------------------
    # Core Calculations
    # ----------------------------------------------------------
    def duty_cycle(self):
        """Duty cycle: D = (Vout + Vf) / (N * Vin)."""
        denominator = self.N * self.Vin
        if denominator <= 0:
            return self.D_max
        D = (self.Vout_target + self.Vf) / denominator
        return np.clip(D, 0.01, self.D_max)

    def output_voltage(self):
        """Actual output voltage considering losses."""
        D = self.duty_cycle()
        I_out = self.Vout_target / self.R_load
        # Primary current = I_out * N (N = N2/N1, so I_1 = I_2 * N2/N1 = I_out * N)
        I_pri = I_out * self.N

        # Voltage drops (all reflected to secondary side)
        # Rds_on drop at primary is I_pri * Rds_on. Reflected to secondary = (I_pri * Rds_on) * N = I_out * N^2 * Rds_on
        # Average over switching period = D * I_out * N^2 * Rds_on
        V_drop_mosfet = I_out * (self.N ** 2) * self.Rds_on * D
        V_drop_diode = self.Vf
        V_drop_dcr = I_out * self.DCR
        V_drop_xfmr = I_pri * self.Rpri * D * self.N + I_out * self.Rsec * D

        Vout = D * self.N * self.Vin - V_drop_mosfet - V_drop_diode - V_drop_dcr - V_drop_xfmr
        return max(Vout, 0.0)

    def inductor_current_ripple(self):
        """Peak-to-peak inductor current ripple (A)."""
        D = self.duty_cycle()
        V_on = self.N * self.Vin - self.Vout_target - self.Vf
        if V_on <= 0:
            return 0.0
        delta_IL = V_on * D / (self.L * self.Fsw)
        return max(delta_IL, 0.0)

    def average_current(self):
        """Average output/inductor current (A)."""
        return self.Vout_target / self.R_load

    def rms_current(self):
        """RMS inductor current."""
        I_avg = self.average_current()
        delta_IL = self.inductor_current_ripple()
        return np.sqrt(I_avg**2 + (delta_IL**2) / 12.0)

    def primary_rms_current(self):
        """RMS current in primary winding (reflected from secondary)."""
        D = self.duty_cycle()
        I_sec_rms = self.rms_current()
        # Primary current = secondary current * N (where N = N2/N1)
        # Primary only flows during on-time (fraction D of the period)
        I_pri_rms = I_sec_rms * self.N * np.sqrt(D)
        return I_pri_rms

    def is_ccm(self):
        """Check if converter operates in Continuous Conduction Mode."""
        I_avg = self.average_current()
        delta_IL = self.inductor_current_ripple()
        return I_avg > (delta_IL / 2.0)

    # ----------------------------------------------------------
    # Loss Breakdown
    # ----------------------------------------------------------
    def mosfet_conduction_loss(self):
        """MOSFET conduction loss using primary RMS current."""
        I_pri_rms = self.primary_rms_current()
        return I_pri_rms**2 * self.Rds_on

    def mosfet_switching_loss(self):
        """MOSFET switching loss (overlap + Coss)."""
        I_pri_avg = self.average_current() * self.N
        # Voltage across MOSFET when off: Vin + Vin*(N1/N3)
        # With demagnetizing winding N3=N1: V_ds = 2*Vin
        V_ds = 2 * self.Vin
        P_overlap = 0.5 * V_ds * I_pri_avg * (self.t_rise + self.t_fall) * self.Fsw
        P_coss = 0.5 * self.Coss * V_ds**2 * self.Fsw
        return P_overlap + P_coss

    def gate_drive_loss(self):
        """Gate driver loss."""
        return self.Qg * self.Vgs_driver * self.Fsw

    def diode_conduction_loss(self):
        """Output rectifier diode conduction loss."""
        I_avg = self.average_current()
        I_rms = self.rms_current()
        P_vf = self.Vf * I_avg
        P_rd = I_rms**2 * self.Rd
        return P_vf + P_rd

    def transformer_loss(self):
        """Transformer copper loss (primary + secondary windings)."""
        I_pri_rms = self.primary_rms_current()
        I_sec_rms = self.rms_current()
        return I_pri_rms**2 * self.Rpri + I_sec_rms**2 * self.Rsec

    def inductor_loss(self):
        """Output inductor copper loss (DCR)."""
        I_rms = self.rms_current()
        return I_rms**2 * self.DCR

    def capacitor_esr_loss(self):
        """Output capacitor ESR loss."""
        delta_IL = self.inductor_current_ripple()
        I_cap_rms = delta_IL / np.sqrt(12.0)
        return I_cap_rms**2 * self.ESR

    def snubber_loss(self):
        """Leakage inductance snubber loss (RCD clamp approximation)."""
        # Primary peak current = (I_out * N) + (delta_IL * N) / 2
        I_pri_peak = self.average_current() * self.N + (self.inductor_current_ripple() * self.N) / 2
        return 0.5 * self.Lk * I_pri_peak**2 * self.Fsw

    def total_loss(self):
        """Total power loss (W)."""
        return (self.mosfet_conduction_loss() +
                self.mosfet_switching_loss() +
                self.gate_drive_loss() +
                self.diode_conduction_loss() +
                self.transformer_loss() +
                self.inductor_loss() +
                self.capacitor_esr_loss() +
                self.snubber_loss())

    # ----------------------------------------------------------
    # Performance Metrics
    # ----------------------------------------------------------
    def efficiency(self):
        """Power conversion efficiency (%)."""
        P_out = self.Vout_target**2 / self.R_load
        P_loss = self.total_loss()
        if P_out + P_loss <= 0:
            return 0.0
        return np.clip(P_out / (P_out + P_loss) * 100.0, 0.0, 100.0)

    def voltage_ripple(self):
        """Output voltage ripple (V)."""
        D = self.duty_cycle()
        delta_V_lc = (1 - D) * self.Vout_target / (8 * self.L * self.C * self.Fsw**2)
        delta_IL = self.inductor_current_ripple()
        delta_V_esr = delta_IL * self.ESR
        return np.sqrt(delta_V_lc**2 + delta_V_esr**2)

    def voltage_ripple_percent(self):
        """Output voltage ripple as percentage of Vout."""
        if self.Vout_target == 0:
            return 0.0
        return self.voltage_ripple() / self.Vout_target * 100.0

    def line_regulation(self, Vin_min=None, Vin_max=None):
        """Line regulation (%) — Vout change when Vin varies ±10%."""
        if Vin_min is None:
            Vin_min = self.Vin * 0.9
        if Vin_max is None:
            Vin_max = self.Vin * 1.1
        conv_min = ForwardConverter(Vin_min, self.Vout_target, self.N, self.L, self.C, self.Fsw, self.R_load)
        conv_max = ForwardConverter(Vin_max, self.Vout_target, self.N, self.L, self.C, self.Fsw, self.R_load)
        Vout_min = conv_min.output_voltage()
        Vout_max = conv_max.output_voltage()
        if self.Vout_target == 0:
            return 0.0
        return abs(Vout_max - Vout_min) / self.Vout_target * 100.0

    def load_regulation(self, R_min=None, R_max=None):
        """Load regulation (%) — Vout change when load varies 50%~100%."""
        if R_min is None:
            R_min = self.R_load
        if R_max is None:
            R_max = self.R_load * 2.0
        conv_full = ForwardConverter(self.Vin, self.Vout_target, self.N, self.L, self.C, self.Fsw, R_min)
        conv_light = ForwardConverter(self.Vin, self.Vout_target, self.N, self.L, self.C, self.Fsw, R_max)
        Vout_full = conv_full.output_voltage()
        Vout_light = conv_light.output_voltage()
        if self.Vout_target == 0:
            return 0.0
        return abs(Vout_light - Vout_full) / self.Vout_target * 100.0

    def evaluate(self):
        """Evaluate all performance metrics."""
        return {
            "topology": self.TOPOLOGY,
            "Vin": self.Vin,
            "Vout_target": self.Vout_target,
            "N": self.N,
            "L_uH": self.L * 1e6,
            "C_uF": self.C * 1e6,
            "Fsw_kHz": self.Fsw / 1e3,
            "R_load": self.R_load,
            "duty_cycle": self.duty_cycle(),
            "Vout_actual": self.output_voltage(),
            "I_avg": self.average_current(),
            "I_rms": self.rms_current(),
            "I_pri_rms": self.primary_rms_current(),
            "delta_IL": self.inductor_current_ripple(),
            "is_ccm": self.is_ccm(),
            "efficiency": self.efficiency(),
            "voltage_ripple_V": self.voltage_ripple(),
            "voltage_ripple_pct": self.voltage_ripple_percent(),
            "line_regulation_pct": self.line_regulation(),
            "load_regulation_pct": self.load_regulation(),
            "P_total_loss": self.total_loss(),
            "P_mosfet_cond": self.mosfet_conduction_loss(),
            "P_mosfet_sw": self.mosfet_switching_loss(),
            "P_gate": self.gate_drive_loss(),
            "P_diode": self.diode_conduction_loss(),
            "P_transformer": self.transformer_loss(),
            "P_inductor": self.inductor_loss(),
            "P_cap_esr": self.capacitor_esr_loss(),
            "P_snubber": self.snubber_loss(),
        }

    def loss_breakdown(self):
        """Return loss breakdown as dict (W)."""
        return {
            "MOSFET导通损耗": self.mosfet_conduction_loss(),
            "MOSFET开关损耗": self.mosfet_switching_loss(),
            "栅极驱动损耗": self.gate_drive_loss(),
            "二极管导通损耗": self.diode_conduction_loss(),
            "变压器铜损": self.transformer_loss(),
            "电感铜损": self.inductor_loss(),
            "电容ESR损耗": self.capacitor_esr_loss(),
            "缓冲电路损耗": self.snubber_loss(),
        }


# ============================================================
# Flyback Converter
# ============================================================
class FlybackConverter:
    """
    Analytical model of a single-switch flyback DC-DC converter.

    Topology: Vin → MOSFET → Coupled Inductor/Transformer (N1:N2)
              → Diode rectifier → C_out → R_load

    The flyback converter stores energy in the transformer magnetizing
    inductance during MOSFET on-time, then releases it to the output
    during off-time. No output inductor is needed.

    Parameters
    ----------
    Vin : float — Input voltage (V)
    Vout_target : float — Target output voltage (V)
    N : float — Turns ratio N2/N1 (secondary/primary)
    Lm : float — Magnetizing inductance referred to primary (H)
    C : float — Output capacitance (F)
    Fsw : float — Switching frequency (Hz)
    R_load : float — Load resistance (Ohm)
    """

    TOPOLOGY = "flyback"

    def __init__(self, Vin, Vout_target, N, Lm, C, Fsw, R_load):
        self.Vin = Vin
        self.Vout_target = Vout_target
        self.N = N              # N2/N1
        self.Lm = Lm            # Magnetizing inductance (primary side, H)
        self.C = C
        self.Fsw = Fsw
        self.R_load = R_load

        # Device parameters
        self.Rds_on = DEVICE_PARAMS["Rds_on"]
        self.Vf = DEVICE_PARAMS["Vf"]
        self.Rd = DEVICE_PARAMS["Rd"]
        self.t_rise = DEVICE_PARAMS["t_rise"]
        self.t_fall = DEVICE_PARAMS["t_fall"]
        self.Coss = DEVICE_PARAMS["Coss"]
        self.Qg = DEVICE_PARAMS["Qg"]
        self.Vgs_driver = DEVICE_PARAMS["Vgs_driver"]

        # Parasitic parameters
        C_uF = C * 1e6
        self.ESR = compute_capacitor_esr(C_uF)
        self.Rpri, self.Rsec = compute_transformer_resistance(N)

        # Leakage inductance
        self.Lk = DEVICE_PARAMS["Lk_fraction"] * Lm

    # ----------------------------------------------------------
    # Core Calculations
    # ----------------------------------------------------------
    def duty_cycle(self):
        """
        Duty cycle for flyback in CCM:
        D = (Vout + Vf) / (Vin * N + Vout + Vf)

        Equivalent: Vout = D * Vin * N / (1 - D) - Vf
        """
        numerator = self.Vout_target + self.Vf
        denominator = self.Vin * self.N + self.Vout_target + self.Vf
        if denominator <= 0:
            return 0.5
        D = numerator / denominator
        return np.clip(D, 0.05, 0.65)  # flyback typically D < 0.65

    def output_voltage(self):
        """Actual output voltage considering losses."""
        D = self.duty_cycle()
        I_out = self.Vout_target / self.R_load

        # Primary RMS current (average during on time)
        I_pri_avg = I_out * self.N / (1 - D) if (1 - D) > 0 else 0.0

        # Voltage drops
        V_drop_mosfet = I_pri_avg * self.Rds_on * D * self.N
        V_drop_diode = self.Vf
        V_drop_xfmr = I_pri_avg * self.Rpri * D * self.N + I_out * self.Rsec * (1 - D)

        Vout = D * self.Vin * self.N / (1 - D) - V_drop_mosfet - V_drop_diode - V_drop_xfmr
        return max(Vout, 0.0)

    def magnetizing_current_ripple(self):
        """Peak-to-peak magnetizing current ripple (primary side, A)."""
        D = self.duty_cycle()
        delta_Im = self.Vin * D / (self.Lm * self.Fsw)
        return max(delta_Im, 0.0)

    def average_current(self):
        """Average output current (A)."""
        return self.Vout_target / self.R_load

    def primary_average_current(self):
        """Average primary magnetizing current during on-time."""
        D = self.duty_cycle()
        I_out = self.average_current()
        if (1 - D) == 0:
            return 0.0
        # In CCM, average primary current during on-time
        return I_out * self.N / (1 - D)

    def primary_rms_current(self):
        """RMS current in primary (MOSFET)."""
        D = self.duty_cycle()
        I_avg_pri = self.primary_average_current()
        delta_Im = self.magnetizing_current_ripple()
        # RMS during on-time, zero during off-time
        I_rms_on = np.sqrt(I_avg_pri**2 + (delta_Im**2) / 12.0)
        return I_rms_on * np.sqrt(D)

    def secondary_rms_current(self):
        """RMS current in secondary (output diode)."""
        D = self.duty_cycle()
        I_out = self.average_current()
        delta_Im = self.magnetizing_current_ripple()
        # Secondary current flows during (1-D)
        I_sec_avg = I_out / (1 - D)
        delta_I_sec = delta_Im * self.N  # reflected to secondary
        I_rms_off = np.sqrt(I_sec_avg**2 + (delta_I_sec**2) / 12.0)
        return I_rms_off * np.sqrt(1 - D)

    def is_ccm(self):
        """Check if converter operates in CCM."""
        I_avg_pri = self.primary_average_current()
        delta_Im = self.magnetizing_current_ripple()
        return I_avg_pri > (delta_Im / 2.0)

    # ----------------------------------------------------------
    # Loss Breakdown
    # ----------------------------------------------------------
    def mosfet_conduction_loss(self):
        """MOSFET conduction loss."""
        I_pri_rms = self.primary_rms_current()
        return I_pri_rms**2 * self.Rds_on

    def mosfet_switching_loss(self):
        """MOSFET switching loss."""
        I_pri_peak = self.primary_average_current() + self.magnetizing_current_ripple() / 2
        # Voltage across MOSFET ≈ Vin + Vout/N (reflected output voltage)
        V_ds = self.Vin + self.Vout_target / self.N
        P_overlap = 0.5 * V_ds * I_pri_peak * (self.t_rise + self.t_fall) * self.Fsw
        P_coss = 0.5 * self.Coss * V_ds**2 * self.Fsw
        return P_overlap + P_coss

    def gate_drive_loss(self):
        """Gate driver loss."""
        return self.Qg * self.Vgs_driver * self.Fsw

    def diode_conduction_loss(self):
        """Output rectifier diode conduction loss."""
        I_out = self.average_current()
        I_sec_rms = self.secondary_rms_current()
        P_vf = self.Vf * I_out
        P_rd = I_sec_rms**2 * self.Rd
        return P_vf + P_rd

    def transformer_loss(self):
        """Transformer copper loss (primary + secondary)."""
        I_pri_rms = self.primary_rms_current()
        I_sec_rms = self.secondary_rms_current()
        return I_pri_rms**2 * self.Rpri + I_sec_rms**2 * self.Rsec

    def capacitor_esr_loss(self):
        """Output capacitor ESR loss from pulsating current."""
        D = self.duty_cycle()
        I_out = self.average_current()
        # In flyback, output capacitor carries high ripple current
        I_cap_rms = I_out * np.sqrt(D / (1 - D))
        return I_cap_rms**2 * self.ESR

    def snubber_loss(self):
        """Leakage inductance snubber loss (RCD clamp)."""
        I_pri_peak = self.primary_average_current() + self.magnetizing_current_ripple() / 2
        return 0.5 * self.Lk * I_pri_peak**2 * self.Fsw

    def total_loss(self):
        """Total power loss (W)."""
        return (self.mosfet_conduction_loss() +
                self.mosfet_switching_loss() +
                self.gate_drive_loss() +
                self.diode_conduction_loss() +
                self.transformer_loss() +
                self.capacitor_esr_loss() +
                self.snubber_loss())

    # ----------------------------------------------------------
    # Performance Metrics
    # ----------------------------------------------------------
    def efficiency(self):
        """Power conversion efficiency (%)."""
        P_out = self.Vout_target**2 / self.R_load
        P_loss = self.total_loss()
        if P_out + P_loss <= 0:
            return 0.0
        return np.clip(P_out / (P_out + P_loss) * 100.0, 0.0, 100.0)

    def voltage_ripple(self):
        """
        Output voltage ripple (V).
        For flyback, dominant source is output capacitor ESR × pulsating current.
        """
        D = self.duty_cycle()
        I_out = self.average_current()
        # ESR ripple (dominant in flyback)
        I_peak_sec = I_out / (1 - D) + self.magnetizing_current_ripple() * self.N / 2
        delta_V_esr = I_peak_sec * self.ESR
        # Charge-based ripple
        delta_V_charge = I_out * D / (self.C * self.Fsw)
        return np.sqrt(delta_V_esr**2 + delta_V_charge**2)

    def voltage_ripple_percent(self):
        """Output voltage ripple as percentage."""
        if self.Vout_target == 0:
            return 0.0
        return self.voltage_ripple() / self.Vout_target * 100.0

    def line_regulation(self, Vin_min=None, Vin_max=None):
        """Line regulation (%) — Vout change when Vin varies ±10%."""
        if Vin_min is None:
            Vin_min = self.Vin * 0.9
        if Vin_max is None:
            Vin_max = self.Vin * 1.1
        conv_min = FlybackConverter(Vin_min, self.Vout_target, self.N, self.Lm, self.C, self.Fsw, self.R_load)
        conv_max = FlybackConverter(Vin_max, self.Vout_target, self.N, self.Lm, self.C, self.Fsw, self.R_load)
        Vout_min = conv_min.output_voltage()
        Vout_max = conv_max.output_voltage()
        if self.Vout_target == 0:
            return 0.0
        return abs(Vout_max - Vout_min) / self.Vout_target * 100.0

    def load_regulation(self, R_min=None, R_max=None):
        """Load regulation (%) — Vout change when load varies 50%~100%."""
        if R_min is None:
            R_min = self.R_load
        if R_max is None:
            R_max = self.R_load * 2.0
        conv_full = FlybackConverter(self.Vin, self.Vout_target, self.N, self.Lm, self.C, self.Fsw, R_min)
        conv_light = FlybackConverter(self.Vin, self.Vout_target, self.N, self.Lm, self.C, self.Fsw, R_max)
        Vout_full = conv_full.output_voltage()
        Vout_light = conv_light.output_voltage()
        if self.Vout_target == 0:
            return 0.0
        return abs(Vout_light - Vout_full) / self.Vout_target * 100.0

    def evaluate(self):
        """Evaluate all performance metrics."""
        return {
            "topology": self.TOPOLOGY,
            "Vin": self.Vin,
            "Vout_target": self.Vout_target,
            "N": self.N,
            "Lm_uH": self.Lm * 1e6,
            "C_uF": self.C * 1e6,
            "Fsw_kHz": self.Fsw / 1e3,
            "R_load": self.R_load,
            "duty_cycle": self.duty_cycle(),
            "Vout_actual": self.output_voltage(),
            "I_avg": self.average_current(),
            "I_pri_rms": self.primary_rms_current(),
            "I_sec_rms": self.secondary_rms_current(),
            "delta_Im": self.magnetizing_current_ripple(),
            "is_ccm": self.is_ccm(),
            "efficiency": self.efficiency(),
            "voltage_ripple_V": self.voltage_ripple(),
            "voltage_ripple_pct": self.voltage_ripple_percent(),
            "line_regulation_pct": self.line_regulation(),
            "load_regulation_pct": self.load_regulation(),
            "P_total_loss": self.total_loss(),
            "P_mosfet_cond": self.mosfet_conduction_loss(),
            "P_mosfet_sw": self.mosfet_switching_loss(),
            "P_gate": self.gate_drive_loss(),
            "P_diode": self.diode_conduction_loss(),
            "P_transformer": self.transformer_loss(),
            "P_cap_esr": self.capacitor_esr_loss(),
            "P_snubber": self.snubber_loss(),
        }

    def loss_breakdown(self):
        """Return loss breakdown as dict (W)."""
        return {
            "MOSFET导通损耗": self.mosfet_conduction_loss(),
            "MOSFET开关损耗": self.mosfet_switching_loss(),
            "栅极驱动损耗": self.gate_drive_loss(),
            "二极管导通损耗": self.diode_conduction_loss(),
            "变压器铜损": self.transformer_loss(),
            "电容ESR损耗": self.capacitor_esr_loss(),
            "缓冲电路损耗": self.snubber_loss(),
        }


# ============================================================
# Batch evaluation
# ============================================================
def evaluate_batch(params_list, topology="forward"):
    """
    Evaluate multiple parameter combinations.

    Parameters
    ----------
    params_list : list of dict
    topology : str — "forward" or "flyback"
    """
    results = []
    for params in params_list:
        try:
            if topology == "forward":
                conv = ForwardConverter(**params)
            else:
                conv = FlybackConverter(**params)
            result = conv.evaluate()
            result["valid"] = True
        except Exception as e:
            result = {**params, "valid": False, "error": str(e)}
        results.append(result)
    return results


# ============================================================
# Quick test
# ============================================================
if __name__ == "__main__":
    print("=" * 65)
    print("Forward Converter — Baseline Evaluation")
    print("=" * 65)
    # Typical forward: Vin=48V → Vout=12V, N=0.5 (step-down), 100kHz
    fwd = ForwardConverter(
        Vin=48.0, Vout_target=12.0, N=0.5,
        L=100e-6, C=100e-6, Fsw=100e3, R_load=5.0,
    )
    result = fwd.evaluate()
    for key, val in result.items():
        if isinstance(val, float):
            print(f"  {key:25s}: {val:.4f}")
        else:
            print(f"  {key:25s}: {val}")

    print(f"\n--- Loss Breakdown ---")
    for name, val in fwd.loss_breakdown().items():
        print(f"  {name:20s}: {val:.4f} W")
    print(f"  {'总损耗':20s}: {fwd.total_loss():.4f} W")
    print(f"  {'效率':20s}: {fwd.efficiency():.2f} %")

    print(f"\n{'=' * 65}")
    print("Flyback Converter — Baseline Evaluation")
    print("=" * 65)
    # Typical flyback: Vin=48V → Vout=12V, N=0.5, 100kHz
    flb = FlybackConverter(
        Vin=48.0, Vout_target=12.0, N=0.5,
        Lm=200e-6, C=100e-6, Fsw=100e3, R_load=5.0,
    )
    result = flb.evaluate()
    for key, val in result.items():
        if isinstance(val, float):
            print(f"  {key:25s}: {val:.4f}")
        else:
            print(f"  {key:25s}: {val}")

    print(f"\n--- Loss Breakdown ---")
    for name, val in flb.loss_breakdown().items():
        print(f"  {name:20s}: {val:.4f} W")
    print(f"  {'总损耗':20s}: {flb.total_loss():.4f} W")
    print(f"  {'效率':20s}: {flb.efficiency():.2f} %")
