"""
Boost DC-DC Converter Analytical Model (RMS-Corrected)

Uses improved analytical formulas with RMS current calculations
for higher accuracy loss estimation compared to simple average-current models.

References:
    [1] R. W. Erickson, D. Maksimovic, "Fundamentals of Power Electronics," 3rd ed., Springer, 2020.
    [2] N. Mohan, T. M. Undeland, W. P. Robbins, "Power Electronics: Converters, Applications, and Design," Wiley, 2003.
"""

import numpy as np


# ============================================================
# Device Parameters (IPD320N20N3 MOSFET + Schottky Diode)
# ============================================================
DEVICE_PARAMS = {
    # MOSFET: IPD320N20N3 (200V, 34A, Rds_on=32mΩ)
    "Rds_on": 0.032,        # On-resistance (Ohm)
    "Qg": 23e-9,            # Total gate charge (C)
    "Vgs_driver": 10.0,     # Gate driver voltage (V)
    "t_rise": 9e-9,         # Rise time (s)
    "t_fall": 5e-9,         # Fall time (s)
    "Coss": 130e-12,        # Output capacitance (F)

    # Diode (Schottky)
    "Vf": 0.45,             # Forward voltage drop (V)
    "Rd": 0.015,            # Dynamic resistance (Ohm)

    # Inductor parasitic
    "DCR_per_uH": 0.001,    # DCR roughly scales with inductance (Ohm/uH)
    "DCR_base": 0.02,       # Base DCR (Ohm)

    # Capacitor ESR
    "ESR_per_uF": 0.0005,   # ESR roughly inversely scales (Ohm*uF)
    "ESR_base": 0.01,       # Base ESR (Ohm)
}


def compute_inductor_dcr(L_uH):
    """Estimate inductor DCR based on inductance value."""
    return DEVICE_PARAMS["DCR_base"] + DEVICE_PARAMS["DCR_per_uH"] * L_uH


def compute_capacitor_esr(C_uF):
    """Estimate capacitor ESR based on capacitance value."""
    return DEVICE_PARAMS["ESR_base"] + DEVICE_PARAMS["ESR_per_uF"] / max(C_uF, 1.0)


class BoostConverter:
    """
    Analytical model of a Boost DC-DC converter.

    Parameters
    ----------
    Vin : float
        Input voltage (V)
    Vout_target : float
        Target output voltage (V)
    L : float
        Inductance (H)
    C : float
        Capacitance (F)
    Fsw : float
        Switching frequency (Hz)
    R_load : float
        Load resistance (Ohm)
    """

    def __init__(self, Vin, Vout_target, L, C, Fsw, R_load):
        self.Vin = Vin
        self.Vout_target = Vout_target
        self.L = L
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

        # Derived parasitic parameters
        L_uH = L * 1e6
        C_uF = C * 1e6
        self.DCR = compute_inductor_dcr(L_uH)
        self.ESR = compute_capacitor_esr(C_uF)

    # ----------------------------------------------------------
    # Core Calculations
    # ----------------------------------------------------------
    def duty_cycle(self):
        """Ideal duty cycle (corrected for diode drop) for Boost converter."""
        # Boost: D = 1 - Vin/(Vout + Vf) (corrected for losses)
        D = 1 - (self.Vin) / (self.Vout_target + self.Vf + self.Rds_on * self.Vout_target / self.R_load)
        return np.clip(D, 0.01, 0.99)

    def output_voltage(self):
        """Actual output voltage considering losses for Boost converter."""
        D = self.duty_cycle()
        I_out = self.Vout_target / self.R_load
        I_avg_inductor = I_out / (1 - D)  # Boost inductor avg current = Iout/(1-D)

        # Voltage drops from losses (Boost topology)
        V_drop_mosfet = I_avg_inductor * self.Rds_on * D  # MOSFET conducts inductor current (D period)
        V_drop_diode = self.Vf * (1 - D) + I_out * self.Rd * (1 - D)  # Diode conducts output current (1-D period)
        V_drop_dcr = I_avg_inductor * self.DCR  # Inductor DCR drop (carries avg inductor current)

        # Boost output voltage formula: Vout = Vin/(1-D) - total_drop
        Vout = (self.Vin / (1 - D)) - V_drop_mosfet - V_drop_diode - V_drop_dcr
        return max(Vout, 0.0)

    def inductor_current_ripple(self):
        """Peak-to-peak inductor current ripple (A) for Boost converter."""
        D = self.duty_cycle()
        # Boost: ΔIL = Vin * D / (L * Fsw)
        delta_IL = (self.Vin * D) / (self.L * self.Fsw)
        return delta_IL

    def average_current(self):
        """Average output current (A) — inductor avg current = Iout/(1-D)."""
        return self.Vout_target / self.R_load

    def rms_current(self):
        """RMS inductor current (more accurate than average for loss calc) for Boost."""
        I_avg_inductor = self.average_current() / (1 - self.duty_cycle())  # Boost inductor avg current
        delta_IL = self.inductor_current_ripple()
        # RMS current for triangular ripple (Boost inductor current)
        I_rms = np.sqrt(I_avg_inductor**2 + (delta_IL**2) / 12.0)
        return I_rms

    def is_ccm(self):
        """Check if converter operates in Continuous Conduction Mode (Boost)."""
        I_avg_inductor = self.average_current() / (1 - self.duty_cycle())
        delta_IL = self.inductor_current_ripple()
        # CCM if avg current > ripple/2 (Boost critical condition)
        return I_avg_inductor > (delta_IL / 2.0)

    # ----------------------------------------------------------
    # Loss Breakdown (RMS-corrected)
    # ----------------------------------------------------------
    def mosfet_conduction_loss(self):
        """MOSFET conduction loss using RMS current (Boost)."""
        D = self.duty_cycle()
        I_rms = self.rms_current()
        # MOSFET conducts inductor RMS current during D period
        return I_rms**2 * self.Rds_on * D

    def mosfet_switching_loss(self):
        """MOSFET switching loss (voltage-current overlap + Coss) for Boost."""
        I_avg_inductor = self.average_current() / (1 - self.duty_cycle())
        # Overlap loss (Boost: Vin is applied during switching, inductor current is avg inductor current)
        P_overlap = 0.5 * self.Vin * I_avg_inductor * (self.t_rise + self.t_fall) * self.Fsw
        # Output capacitance loss (same as Buck, voltage-dependent)
        P_coss = 0.5 * self.Coss * self.Vin**2 * self.Fsw
        return P_overlap + P_coss

    def gate_drive_loss(self):
        """Gate driver loss (same as Buck, topology-agnostic)."""
        return self.Qg * self.Vgs_driver * self.Fsw

    def diode_conduction_loss(self):
        """Diode conduction loss using RMS current (Boost)."""
        D = self.duty_cycle()
        I_avg = self.average_current()
        I_rms_diode = np.sqrt(I_avg**2 + (self.inductor_current_ripple()**2) / 12.0)  # Diode RMS current
        # Diode conducts output current + ripple during (1-D) period
        P_vf = self.Vf * I_avg * (1 - D)
        P_rd = I_rms_diode**2 * self.Rd * (1 - D)
        return P_vf + P_rd

    def inductor_loss(self):
        """Inductor copper loss (DCR) using RMS current (Boost)."""
        I_rms = self.rms_current()
        return I_rms**2 * self.DCR

    def capacitor_esr_loss(self):
        """Capacitor ESR loss from ripple current (Boost)."""
        delta_IL = self.inductor_current_ripple()
        # Boost output cap ripple current = inductor ripple current (1-D)
        I_cap_rms = delta_IL * (1 - self.duty_cycle()) / np.sqrt(12.0)
        return I_cap_rms**2 * self.ESR

    def total_loss(self):
        """Total power loss (W)."""
        return (self.mosfet_conduction_loss() +
                self.mosfet_switching_loss() +
                self.gate_drive_loss() +
                self.diode_conduction_loss() +
                self.inductor_loss() +
                self.capacitor_esr_loss())

    # ----------------------------------------------------------
    # Performance Metrics (Optimization Objectives)
    # ----------------------------------------------------------
    def efficiency(self):
        """Power conversion efficiency (%)."""
        P_out = self.Vout_target**2 / self.R_load
        P_loss = self.total_loss()
        if P_out + P_loss <= 0:
            return 0.0
        eta = P_out / (P_out + P_loss) * 100.0
        return np.clip(eta, 0.0, 100.0)

    def voltage_ripple(self):
        """Output voltage ripple (V) — Boost converter topology."""
        D = self.duty_cycle()
        delta_IL = self.inductor_current_ripple()

        # Boost output ripple: LC filter + ESR contribution
        # LC ripple (Boost: charge/discharge of output cap from inductor ripple)
        delta_V_lc = delta_IL * (1 - D) / (8 * self.C * self.Fsw)
        # ESR ripple (Boost: inductor ripple current flows through ESR)
        delta_V_esr = delta_IL * (1 - D) * self.ESR

        # Total ripple (RSS combination)
        delta_V = np.sqrt(delta_V_lc**2 + delta_V_esr**2)
        return delta_V

    def voltage_ripple_percent(self):
        """Output voltage ripple as percentage of Vout."""
        return self.voltage_ripple() / self.Vout_target * 100.0

    def line_regulation(self, Vin_min=None, Vin_max=None):
        """
        Line regulation (%) — Vout change when Vin varies ±10%.
        Lower is better.
        """
        if Vin_min is None:
            Vin_min = self.Vin * 0.9
        if Vin_max is None:
            Vin_max = self.Vin * 1.1

        # Vout at Vin_min
        conv_min = BoostConverter(Vin_min, self.Vout_target, self.L, self.C, self.Fsw, self.R_load)
        Vout_min = conv_min.output_voltage()

        # Vout at Vin_max
        conv_max = BoostConverter(Vin_max, self.Vout_target, self.L, self.C, self.Fsw, self.R_load)
        Vout_max = conv_max.output_voltage()

        if self.Vout_target == 0:
            return 0.0
        return abs(Vout_max - Vout_min) / self.Vout_target * 100.0

    def load_regulation(self, R_min=None, R_max=None):
        """
        Load regulation (%) — Vout change when load varies from 50% to 100%.
        Lower is better.
        """
        if R_min is None:
            R_min = self.R_load          # Full load
        if R_max is None:
            R_max = self.R_load * 2.0    # Half load (lighter)

        conv_full = BoostConverter(self.Vin, self.Vout_target, self.L, self.C, self.Fsw, R_min)
        Vout_full = conv_full.output_voltage()

        conv_light = BoostConverter(self.Vin, self.Vout_target, self.L, self.C, self.Fsw, R_max)
        Vout_light = conv_light.output_voltage()

        if self.Vout_target == 0:
            return 0.0
        return abs(Vout_light - Vout_full) / self.Vout_target * 100.0

    # ----------------------------------------------------------
    # All-in-one evaluation
    # ----------------------------------------------------------
    def evaluate(self):
        """
        Evaluate all performance metrics.

        Returns
        -------
        dict : Performance metrics
        """
        return {
            "Vin": self.Vin,
            "Vout_target": self.Vout_target,
            "L_uH": self.L * 1e6,
            "C_uF": self.C * 1e6,
            "Fsw_kHz": self.Fsw / 1e3,
            "R_load": self.R_load,
            "duty_cycle": self.duty_cycle(),
            "Vout_actual": self.output_voltage(),
            "I_avg": self.average_current(),
            "I_rms": self.rms_current(),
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
            "P_inductor": self.inductor_loss(),
            "P_cap_esr": self.capacitor_esr_loss(),
        }

    def loss_breakdown(self):
        """Return loss breakdown as dict (W)."""
        return {
            "MOSFET Conduction": self.mosfet_conduction_loss(),
            "MOSFET Switching": self.mosfet_switching_loss(),
            "Gate Drive": self.gate_drive_loss(),
            "Diode Conduction": self.diode_conduction_loss(),
            "Inductor DCR": self.inductor_loss(),
            "Capacitor ESR": self.capacitor_esr_loss(),
        }


# ============================================================
# Batch evaluation function (for dataset generation)
# ============================================================
def evaluate_batch(params_list):
    """
    Evaluate multiple parameter combinations.

    Parameters
    ----------
    params_list : list of dict
        Each dict has keys: Vin, Vout_target, L, C, Fsw, R_load

    Returns
    -------
    list of dict : Evaluation results
    """
    results = []
    for params in params_list:
        try:
            conv = BoostConverter(**params)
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
    # Default parameters for Boost converter (Vin < Vout)
    conv = BoostConverter(
        Vin=24.0,          # Input voltage (Boost: lower than Vout)
        Vout_target=48.0,  # Target output voltage
        L=100e-6,          # 100µH
        C=51e-6,           # 51µF
        Fsw=50e3,          # 50kHz (Boost typically higher freq than Buck)
        R_load=10.0,       # 10Ω load
    )

    print("=" * 60)
    print("Boost Converter Analytical Model — Baseline Evaluation")
    print("=" * 60)

    result = conv.evaluate()
    for key, val in result.items():
        if isinstance(val, float):
            print(f"  {key:25s}: {val:.4f}")
        else:
            print(f"  {key:25s}: {val}")

    print("\n--- Loss Breakdown ---")
    for name, val in conv.loss_breakdown().items():
        print(f"  {name:25s}: {val:.4f} W")

    print(f"\n  Total Loss:               {conv.total_loss():.4f} W")
    print(f"  Output Power:             {48**2/10:.2f} W")
    print(f"  Efficiency:               {conv.efficiency():.2f} %")