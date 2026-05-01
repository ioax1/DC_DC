"""
Buck DC-DC Converter ML-Based Multi-Objective Optimization

Full pipeline: Dataset Generation → ML Training → NSGA-II Optimization → Visualization

Usage:
    python main.py              # Run full pipeline
    python main.py --step 1     # Run only dataset generation
    python main.py --step 2     # Run only ML training
    python main.py --step 3     # Run only optimization
    python main.py --step 4     # Run only visualization
"""

import os
import sys
import argparse
import time


def step1_generate_dataset():
    """Step 1: Generate dataset using analytical model + LHS sampling."""
    print("\n" + "=" * 70)
    print("STEP 1: Dataset Generation (Analytical Model + LHS Sampling)")
    print("=" * 70)
    from src.generate_dataset import generate_dataset
    df = generate_dataset(n_samples=2000, seed=42, output_dir="data")
    print(f"\n✓ Dataset generated: {len(df)} valid samples → data/dataset_clean.csv")
    return df


def step2_train_models():
    """Step 2: Train and compare ML surrogate models."""
    print("\n" + "=" * 70)
    print("STEP 2: ML Surrogate Model Training & Comparison")
    print("=" * 70)
    from src.train_model import load_dataset, train_and_evaluate
    X, y, df = load_dataset("data/dataset_clean.csv")
    results, best_model, scaler = train_and_evaluate(X, y, output_dir="results")
    print(f"\n✓ Models trained. Best model saved → results/best_model.pkl")
    return results


def step3_optimize():
    """Step 3: NSGA-II multi-objective optimization."""
    print("\n" + "=" * 70)
    print("STEP 3: NSGA-II Multi-Objective Optimization")
    print("=" * 70)
    from src.optimize import load_surrogate_model, run_optimization
    model, scaler = load_surrogate_model()
    pareto_df = run_optimization(model, scaler, output_dir="results")
    print(f"\n✓ Optimization complete. {len(pareto_df)} Pareto solutions → results/pareto_front.csv")
    return pareto_df


def step4_visualize():
    """Step 4: Generate all visualization figures."""
    print("\n" + "=" * 70)
    print("STEP 4: Visualization")
    print("=" * 70)
    from src.visualize import generate_all_figures
    generate_all_figures(
        data_path="data/dataset_clean.csv",
        pareto_path="results/pareto_front.csv",
        output_dir="figures",
    )
    print(f"\n✓ All figures saved → figures/")


def main():
    parser = argparse.ArgumentParser(description="Buck Converter ML Optimization Pipeline")
    parser.add_argument("--step", type=int, default=0,
                        help="Run specific step (1-4). 0 = run all.")
    parser.add_argument("--samples", type=int, default=2000,
                        help="Number of LHS samples for dataset generation.")
    args = parser.parse_args()

    t_start = time.time()

    print("=" * 70)
    print("  Buck DC-DC Converter — ML-Based Multi-Objective Optimization")
    print("=" * 70)
    print(f"  Target: Vin=48V → Vout=24V, MOSFET=IPD320N20N3")
    print(f"  Objectives: Efficiency, Ripple, Line Regulation, Load Regulation")
    print(f"  Method: Analytical Model + LHS + ML Surrogate + NSGA-II")
    print("=" * 70)

    if args.step == 0 or args.step == 1:
        step1_generate_dataset()

    if args.step == 0 or args.step == 2:
        step2_train_models()

    if args.step == 0 or args.step == 3:
        step3_optimize()

    if args.step == 0 or args.step == 4:
        step4_visualize()

    elapsed = time.time() - t_start
    print(f"\n{'=' * 70}")
    print(f"  Pipeline complete! Total time: {elapsed:.1f}s")
    print(f"{'=' * 70}")
    print(f"\nOutput files:")
    print(f"  data/dataset_clean.csv        — {2000}+ samples dataset")
    print(f"  results/best_model.pkl        — Trained surrogate model")
    print(f"  results/pareto_front.csv      — Pareto-optimal solutions")
    print(f"  results/top_solutions.json    — Top recommended designs")
    print(f"  results/model_comparison.json — ML model comparison")
    print(f"  figures/*.png                 — All visualization figures")


if __name__ == "__main__":
    main()
