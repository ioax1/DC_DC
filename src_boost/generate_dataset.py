"""
Dataset Generation for Boost Converter ML Optimization

Uses Latin Hypercube Sampling (LHS) to uniformly cover the parameter space,
then evaluates each combination using the analytical circuit model.

Generates a CSV file with input parameters and output performance metrics.
"""

import os
import time
import numpy as np
import pandas as pd
from scipy.stats.qmc import LatinHypercube
from src_boost.circuit_model import BoostConverter  # 替换为Boost变换器模型


# ============================================================
# Parameter Space Definition (适配Boost变换器特性)
# ============================================================
PARAM_SPACE = {
    "L_uH":    (5.0, 200.0),       # Boost电感范围更小: 5µH ~ 200µH
    "C_uF":    (20.0, 300.0),      # Boost输出电容更大: 20µF ~ 300µF
    "Fsw_kHz": (20.0, 500.0),      # Boost常用更高开关频率: 20kHz ~ 500kHz
    "R_load":  (10.0, 100.0),      # Boost负载电阻范围: 10Ω ~ 100Ω
    "Vin":     (12.0, 24.0),       # Boost输入电压: 12V ~ 24V (典型车载/工业输入)
}

# Fixed parameters
VOUT_TARGET = 48.0  # Boost目标输出电压 (48V，高于输入电压)


def generate_lhs_samples(n_samples, param_space, seed=42):
    """
    Generate parameter samples using Latin Hypercube Sampling.

    Parameters
    ----------
    n_samples : int
        Number of samples to generate
    param_space : dict
        Parameter ranges {name: (min, max)}
    seed : int
        Random seed for reproducibility

    Returns
    -------
    pd.DataFrame : Sampled parameters
    """
    n_params = len(param_space)
    param_names = list(param_space.keys())

    # LHS generates values in [0, 1], scale to actual ranges
    sampler = LatinHypercube(d=n_params, seed=seed)
    lhs_samples = sampler.random(n=n_samples)

    samples = {}
    for i, name in enumerate(param_names):
        low, high = param_space[name]
        samples[name] = lhs_samples[:, i] * (high - low) + low

    return pd.DataFrame(samples)


def evaluate_samples(df_params, Vout_target=VOUT_TARGET):
    """
    Evaluate all parameter combinations using the analytical model.

    Parameters
    ----------
    df_params : pd.DataFrame
        Parameter samples with columns: L_uH, C_uF, Fsw_kHz, R_load, Vin
    Vout_target : float
        Target output voltage

    Returns
    -------
    pd.DataFrame : Full dataset with inputs and outputs
    """
    results = []
    n_total = len(df_params)
    n_valid = 0
    n_invalid = 0

    print(f"Evaluating {n_total} Boost converter parameter combinations...")
    t_start = time.time()

    for idx, row in df_params.iterrows():
        try:
            conv = BoostConverter(  # 替换为Boost变换器类
                Vin=row["Vin"],
                Vout_target=Vout_target,
                L=row["L_uH"] * 1e-6,      # Convert µH to H
                C=row["C_uF"] * 1e-6,      # Convert µF to F
                Fsw=row["Fsw_kHz"] * 1e3,  # Convert kHz to Hz
                R_load=row["R_load"],
            )

            result = conv.evaluate()
            result["valid"] = True
            n_valid += 1

        except Exception as e:
            result = {
                "Vin": row["Vin"],
                "Vout_target": Vout_target,
                "L_uH": row["L_uH"],
                "C_uF": row["C_uF"],
                "Fsw_kHz": row["Fsw_kHz"],
                "R_load": row["R_load"],
                "valid": False,
            }
            n_invalid += 1

        results.append(result)

        # Progress
        if (idx + 1) % 500 == 0:
            elapsed = time.time() - t_start
            print(f"  [{idx+1}/{n_total}] {elapsed:.1f}s elapsed, "
                  f"{n_valid} valid, {n_invalid} invalid")

    elapsed = time.time() - t_start
    print(f"Done! {n_valid} valid / {n_invalid} invalid in {elapsed:.1f}s")

    df_results = pd.DataFrame(results)
    return df_results


def filter_valid_ccm(df):
    """Filter dataset to keep only valid CCM (Continuous Conduction Mode) samples."""
    df_valid = df[df["valid"] == True].copy()
    df_ccm = df_valid[df_valid["is_ccm"] == True].copy()
    print(f"Filtering: {len(df)} total → {len(df_valid)} valid → {len(df_ccm)} CCM")
    return df_ccm


def generate_dataset(n_samples=2000, seed=42, output_dir="data"):
    """
    Full pipeline: sample → evaluate → filter → save.

    Parameters
    ----------
    n_samples : int
        Number of LHS samples
    seed : int
        Random seed
    output_dir : str
        Output directory for CSV files

    Returns
    -------
    pd.DataFrame : Final dataset
    """
    os.makedirs(output_dir, exist_ok=True)

    # Step 1: Generate LHS samples
    print(f"\n{'='*60}")
    print(f"Step 1: Generating {n_samples} LHS samples (Boost Converter)")
    print(f"{'='*60}")
    df_params = generate_lhs_samples(n_samples, PARAM_SPACE, seed=seed)
    print(f"Parameter ranges (Boost Converter):")
    for name, (low, high) in PARAM_SPACE.items():
        print(f"  {name:12s}: [{low:.1f}, {high:.1f}]")

    # Step 2: Evaluate
    print(f"\n{'='*60}")
    print(f"Step 2: Evaluating with Boost analytical model")
    print(f"{'='*60}")
    df_full = evaluate_samples(df_params)

    # Save raw dataset
    raw_path = os.path.join(output_dir, "boost_dataset_raw.csv")  # 重命名文件
    df_full.to_csv(raw_path, index=False)
    print(f"Raw Boost dataset saved: {raw_path} ({len(df_full)} rows)")

    # Step 3: Filter
    print(f"\n{'='*60}")
    print(f"Step 3: Filtering valid CCM samples (Boost)")
    print(f"{'='*60}")
    df_clean = filter_valid_ccm(df_full)

    # Save clean dataset
    clean_path = os.path.join(output_dir, "boost_dataset_clean.csv")  # 重命名文件
    df_clean.to_csv(clean_path, index=False)
    print(f"Clean Boost dataset saved: {clean_path} ({len(df_clean)} rows)")

    # Step 4: Summary statistics
    print(f"\n{'='*60}")
    print(f"Boost Dataset Summary")
    print(f"{'='*60}")
    target_cols = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]
    for col in target_cols:
        if col in df_clean.columns:
            print(f"  {col:25s}: mean={df_clean[col].mean():.4f}, "
                  f"std={df_clean[col].std():.4f}, "
                  f"min={df_clean[col].min():.4f}, "
                  f"max={df_clean[col].max():.4f}")

    return df_clean


if __name__ == "__main__":
    df = generate_dataset(n_samples=2000, seed=42, output_dir="data")
    print(f"\nFinal Boost dataset shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")