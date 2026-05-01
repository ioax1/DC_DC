"""
Dataset Generation for Forward/Flyback Converter ML Optimization

Uses Latin Hypercube Sampling (LHS) to uniformly cover the parameter space,
then evaluates each combination using the analytical circuit models.

Generates separate CSV files for forward and flyback topologies.
"""

import os
import time
import numpy as np
import pandas as pd
from scipy.stats.qmc import LatinHypercube
from src_flyback_forward.circuit_model import ForwardConverter, FlybackConverter


# ============================================================
# Parameter Space Definition
# ============================================================
# Shared parameters for both topologies
SHARED_PARAM_SPACE = {
    "N":       (0.2, 1.5),        # Turns ratio N2/N1: 0.2 ~ 1.5
    "C_uF":    (22.0, 470.0),     # Output capacitance: 22µF ~ 470µF
    "Fsw_kHz": (50.0, 300.0),     # Switching frequency: 50kHz ~ 300kHz
    "R_load":  (2.0, 30.0),       # Load resistance: 2Ω ~ 30Ω
    "Vin":     (24.0, 72.0),      # Input voltage: 24V ~ 72V
}

# Forward-specific: output inductance
FORWARD_PARAM_SPACE = {
    **SHARED_PARAM_SPACE,
    "L_uH":    (20.0, 500.0),     # Output inductance: 20µH ~ 500µH
}

# Flyback-specific: magnetizing inductance
FLYBACK_PARAM_SPACE = {
    **SHARED_PARAM_SPACE,
    "Lm_uH":  (50.0, 1000.0),    # Magnetizing inductance: 50µH ~ 1000µH
}

# Fixed target output voltage
VOUT_TARGET = 12.0  # V


def generate_lhs_samples(n_samples, param_space, seed=42):
    """
    Generate parameter samples using Latin Hypercube Sampling.

    Parameters
    ----------
    n_samples : int — Number of samples
    param_space : dict — {name: (min, max)}
    seed : int — Random seed

    Returns
    -------
    pd.DataFrame : Sampled parameters
    """
    n_params = len(param_space)
    param_names = list(param_space.keys())

    sampler = LatinHypercube(d=n_params, seed=seed)
    lhs_samples = sampler.random(n=n_samples)

    samples = {}
    for i, name in enumerate(param_names):
        low, high = param_space[name]
        samples[name] = lhs_samples[:, i] * (high - low) + low

    return pd.DataFrame(samples)


def evaluate_forward_samples(df_params, Vout_target=VOUT_TARGET):
    """Evaluate all forward converter parameter combinations."""
    results = []
    n_total = len(df_params)
    n_valid = 0
    n_invalid = 0

    print(f"[Forward] Evaluating {n_total} parameter combinations...")
    t_start = time.time()

    for idx, row in df_params.iterrows():
        try:
            conv = ForwardConverter(
                Vin=row["Vin"],
                Vout_target=Vout_target,
                N=row["N"],
                L=row["L_uH"] * 1e-6,
                C=row["C_uF"] * 1e-6,
                Fsw=row["Fsw_kHz"] * 1e3,
                R_load=row["R_load"],
            )
            result = conv.evaluate()
            result["valid"] = True
            n_valid += 1
        except Exception as e:
            result = {
                "topology": "forward",
                "Vin": row["Vin"],
                "Vout_target": Vout_target,
                "N": row["N"],
                "L_uH": row["L_uH"],
                "C_uF": row["C_uF"],
                "Fsw_kHz": row["Fsw_kHz"],
                "R_load": row["R_load"],
                "valid": False,
            }
            n_invalid += 1
        results.append(result)

        if (idx + 1) % 500 == 0:
            elapsed = time.time() - t_start
            print(f"  [{idx+1}/{n_total}] {elapsed:.1f}s, "
                  f"{n_valid} valid, {n_invalid} invalid")

    elapsed = time.time() - t_start
    print(f"  Done: {n_valid} valid / {n_invalid} invalid in {elapsed:.1f}s")
    return pd.DataFrame(results)


def evaluate_flyback_samples(df_params, Vout_target=VOUT_TARGET):
    """Evaluate all flyback converter parameter combinations."""
    results = []
    n_total = len(df_params)
    n_valid = 0
    n_invalid = 0

    print(f"[Flyback] Evaluating {n_total} parameter combinations...")
    t_start = time.time()

    for idx, row in df_params.iterrows():
        try:
            conv = FlybackConverter(
                Vin=row["Vin"],
                Vout_target=Vout_target,
                N=row["N"],
                Lm=row["Lm_uH"] * 1e-6,
                C=row["C_uF"] * 1e-6,
                Fsw=row["Fsw_kHz"] * 1e3,
                R_load=row["R_load"],
            )
            result = conv.evaluate()
            result["valid"] = True
            n_valid += 1
        except Exception as e:
            result = {
                "topology": "flyback",
                "Vin": row["Vin"],
                "Vout_target": Vout_target,
                "N": row["N"],
                "Lm_uH": row["Lm_uH"],
                "C_uF": row["C_uF"],
                "Fsw_kHz": row["Fsw_kHz"],
                "R_load": row["R_load"],
                "valid": False,
            }
            n_invalid += 1
        results.append(result)

        if (idx + 1) % 500 == 0:
            elapsed = time.time() - t_start
            print(f"  [{idx+1}/{n_total}] {elapsed:.1f}s, "
                  f"{n_valid} valid, {n_invalid} invalid")

    elapsed = time.time() - t_start
    print(f"  Done: {n_valid} valid / {n_invalid} invalid in {elapsed:.1f}s")
    return pd.DataFrame(results)


def filter_valid_ccm(df, topology_name=""):
    """Filter dataset to keep only valid CCM samples."""
    df_valid = df[df["valid"] == True].copy()
    df_ccm = df_valid[df_valid["is_ccm"] == True].copy()

    # Remove outliers: efficiency < 50% or > 100%
    df_ccm = df_ccm[(df_ccm["efficiency"] > 50) & (df_ccm["efficiency"] <= 100)].copy()

    # Remove extreme ripple
    df_ccm = df_ccm[df_ccm["voltage_ripple_pct"] < 20].copy()

    print(f"  [{topology_name}] Filter: {len(df)} total → {len(df_valid)} valid → "
          f"{len(df_ccm)} CCM (η>50%, ripple<20%)")
    return df_ccm


def generate_dataset(n_samples=2000, seed=42, output_dir="data"):
    """
    Full pipeline: sample → evaluate → filter → save for both topologies.

    Parameters
    ----------
    n_samples : int — LHS samples per topology
    seed : int — Random seed
    output_dir : str — Output directory

    Returns
    -------
    tuple : (df_forward, df_flyback)
    """
    os.makedirs(output_dir, exist_ok=True)

    # ---- Forward Converter ----
    print(f"\n{'='*65}")
    print(f"Forward Converter: Generating {n_samples} LHS samples")
    print(f"{'='*65}")
    print("Parameter ranges:")
    for name, (low, high) in FORWARD_PARAM_SPACE.items():
        print(f"  {name:12s}: [{low:.1f}, {high:.1f}]")

    df_fwd_params = generate_lhs_samples(n_samples, FORWARD_PARAM_SPACE, seed=seed)
    df_fwd_full = evaluate_forward_samples(df_fwd_params)

    # Save raw
    df_fwd_full.to_csv(os.path.join(output_dir, "forward_raw.csv"), index=False)

    # Filter
    df_fwd = filter_valid_ccm(df_fwd_full, "Forward")
    df_fwd.to_csv(os.path.join(output_dir, "forward_clean.csv"), index=False)
    print(f"  Saved: forward_clean.csv ({len(df_fwd)} rows)")

    # ---- Flyback Converter ----
    print(f"\n{'='*65}")
    print(f"Flyback Converter: Generating {n_samples} LHS samples")
    print(f"{'='*65}")
    print("Parameter ranges:")
    for name, (low, high) in FLYBACK_PARAM_SPACE.items():
        print(f"  {name:12s}: [{low:.1f}, {high:.1f}]")

    df_flb_params = generate_lhs_samples(n_samples, FLYBACK_PARAM_SPACE, seed=seed + 1)
    df_flb_full = evaluate_flyback_samples(df_flb_params)

    # Save raw
    df_flb_full.to_csv(os.path.join(output_dir, "flyback_raw.csv"), index=False)

    # Filter
    df_flb = filter_valid_ccm(df_flb_full, "Flyback")
    df_flb.to_csv(os.path.join(output_dir, "flyback_clean.csv"), index=False)
    print(f"  Saved: flyback_clean.csv ({len(df_flb)} rows)")

    # ---- Summary ----
    print(f"\n{'='*65}")
    print("Dataset Summary")
    print(f"{'='*65}")
    target_cols = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]

    for name, df in [("Forward", df_fwd), ("Flyback", df_flb)]:
        print(f"\n  [{name}] {len(df)} samples:")
        for col in target_cols:
            if col in df.columns:
                print(f"    {col:25s}: mean={df[col].mean():.4f}, "
                      f"std={df[col].std():.4f}, "
                      f"range=[{df[col].min():.4f}, {df[col].max():.4f}]")

    return df_fwd, df_flb


if __name__ == "__main__":
    df_fwd, df_flb = generate_dataset(n_samples=2000, seed=42, output_dir="data")
    print(f"\nForward dataset: {df_fwd.shape}")
    print(f"Flyback dataset: {df_flb.shape}")
