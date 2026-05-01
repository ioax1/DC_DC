from typing import Dict, Any, Tuple
import logging

try:
    from src.circuit_model import BuckConverter
except ImportError:
    import sys
    sys.path.append('.')
    from src.circuit_model import BuckConverter

try:
    from src_boost.circuit_model import BoostConverter
except ImportError:
    from src_boost.circuit_model import BoostConverter

logger = logging.getLogger('PowerCore')

class PowerEngine:
    """
    Unified Physics Engine for Power Electronics.
    """

    @staticmethod
    def calculate_ideal(topology: str, vin: float, vout: float, iout: float, fs_khz: float) -> Tuple[float, float, float]:
        """
        Calculates preliminary L and C values based on standard textbook formulas.
        Returns: (L_uH, C_uF, DutyCycle)
        """
        fs = fs_khz * 1000
        if vin <= 0 or vout <= 0 or iout <= 0 or fs_khz <= 0:
            raise ValueError('Vin、Vout、Iout、Fs 必须大于 0')
        if topology == 'buck' and vout >= vin:
            raise ValueError('Buck 降压模式要求输入电压 Vin 大于输出电压 Vout')
        if topology == 'boost' and vout <= vin:
            raise ValueError('Boost 升压模式要求输出电压 Vout 大于输入电压 Vin')
        if topology == 'buck':
            duty = vout / vin
            delta_il = iout * 0.3  # 30% ripple current
            delta_v = vout * 0.005 # 0.5% ripple voltage

            l_val = (vin - vout) * duty / (delta_il * fs) if delta_il > 0 else 0
            c_val = delta_il / (8 * fs * delta_v) if delta_v > 0 else 0

        elif topology == 'boost':
            duty = 1 - (vin / vout)
            iin = iout * (vout / vin)
            delta_il = iin * 0.3
            delta_v = vout * 0.005
            l_val = (vin * duty) / (fs * delta_il) if delta_il > 0 else 0
            c_val = (iout * duty) / (fs * delta_v) if delta_v > 0 else 0

        elif topology == 'flyback':
            # Simplified pre-calculation for flyback
            # Assume N (N2/N1) = Vout / Vin for a nominal duty cycle of ~0.5
            N = vout / vin
            duty = 0.5
            # Lm approx
            iin = iout * vout / vin
            delta_im = iin * 0.4
            l_val = (vin * duty) / (fs * delta_im) if delta_im > 0 else 0
            delta_v = vout * 0.01
            c_val = (iout * duty) / (fs * delta_v) if delta_v > 0 else 0

        elif topology == 'forward':
            # Simplified pre-calculation for forward
            # Assume N (N2/N1) = Vout / (Vin * 0.4) for a nominal duty cycle of ~0.4
            N = vout / (vin * 0.4)
            duty = 0.4
            delta_il = iout * 0.3
            delta_v = vout * 0.01
            l_val = (vin * N - vout) * duty / (fs * delta_il) if delta_il > 0 else 0
            c_val = delta_il / (8 * fs * delta_v) if delta_v > 0 else 0

        else:
            raise ValueError(f"Unknown topology: {topology}")

        return l_val * 1e6, c_val * 1e6, duty

    @staticmethod
    def simulate(topology: str, params: Dict[str, float]) -> Dict[str, Any]:
        """
        Runs the full analytical simulation using existing kernels.
        """
        vin = float(params['Vin'])
        vout = float(params['Vout'])
        iout = float(params['Iout'])
        fs_khz = float(params['Fs'])
        fs_hz = fs_khz * 1000

        # 1. Ideal Pre-calculation (returns uH, uF)
        l_uH, c_uF, duty_ideal = PowerEngine.calculate_ideal(topology, vin, vout, iout, fs_khz)

        r_load = vout / iout if iout > 0 else 1e6

        # 2. Physics Model Execution
        if topology == 'buck':
            # BuckConverter (legacy) expects Henries/Farads
            converter = BuckConverter(
                Vin=vin,
                Vout_target=vout,
                L=l_uH / 1e6,
                C=c_uF / 1e6,
                Fsw=fs_hz,
                R_load=r_load
            )
        elif topology == 'boost':
            # BoostConverter expects Henries/Farads
            converter = BoostConverter(
                Vin=vin,
                Vout_target=vout,
                L=l_uH / 1e6,
                C=c_uF / 1e6,
                Fsw=fs_hz,
                R_load=r_load
            )
        elif topology == 'flyback':
            from src_flyback_forward.circuit_model import FlybackConverter
            N = vout / vin
            converter = FlybackConverter(
                Vin=vin,
                Vout_target=vout,
                N=N,
                Lm=l_uH / 1e6,
                C=c_uF / 1e6,
                Fsw=fs_hz,
                R_load=r_load
            )
        elif topology == 'forward':
            from src_flyback_forward.circuit_model import ForwardConverter
            N = vout / (vin * 0.4) if vin > 0 else 1
            converter = ForwardConverter(
                Vin=vin,
                Vout_target=vout,
                N=N,
                L=l_uH / 1e6,
                C=c_uF / 1e6,
                Fsw=fs_hz,
                R_load=r_load
            )
        else:
            raise ValueError("Topology must be 'buck', 'boost', 'flyback', or 'forward'")

        result = converter.evaluate()

        # 3. Enrich Result for AI Consumption
        return {
            'efficiency': result.get('efficiency', 0),
            'ripple': result.get('voltage_ripple_pct', 0),
            'duty_cycle': result.get('duty_cycle', 0),
            'inductor_val': l_uH,
            'capacitor_val': c_uF,
            'loss_breakdown': {
                'conduction': result.get('P_mosfet_cond', 0) + result.get('P_diode', 0) + result.get('P_cap_esr', 0) + result.get('P_transformer', 0),
                'switching': result.get('P_mosfet_sw', 0) + result.get('P_gate', 0) + result.get('P_snubber', 0),
                'magnetic': result.get('P_inductor', 0)
            },
            'thermal_estimate': 25.0 + (100 - result.get('efficiency', 0)) * 2.5 # Rough heuristic
        }
