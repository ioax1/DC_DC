"""
Forward/Flyback DC-DC Converter ML-Based Multi-Objective Parameter Optimization

Full pipeline:
    1. Generate dataset — LHS sampling + analytical model evaluation
    2. Train ML models — RF, XGBoost, GBM, NN surrogate models
    3. Optimize — NSGA-II multi-objective optimization
    4. Visualize — Publication-quality figures

Usage:
    python main.py              # Run full pipeline
    python main.py --step 1     # Generate dataset only
    python main.py --step 2     # Train models only
    python main.py --step 3     # Optimize only
    python main.py --step 4     # Visualize only
"""

import argparse
import os
import sys
import time


def step1_generate_dataset():
    """Step 1: Generate dataset using analytical models."""
    from src_flyback_forward.generate_dataset import generate_dataset
    print("\n" + "=" * 65)
    print("STEP 1: Dataset Generation (LHS + Analytical Model)")
    print("=" * 65)
    df_fwd, df_flb = generate_dataset(n_samples=2000, seed=42, output_dir="data")
    return df_fwd, df_flb


def step2_train_models():
    """Step 2: Train ML surrogate models."""
    from src_flyback_forward.train_model import train_both_topologies
    print("\n" + "=" * 65)
    print("STEP 2: ML Surrogate Model Training")
    print("=" * 65)
    results = train_both_topologies(output_dir="results")
    return results


def step3_optimize():
    """Step 3: NSGA-II multi-objective optimization."""
    from src_flyback_forward.optimize import optimize_both_topologies
    print("\n" + "=" * 65)
    print("STEP 3: NSGA-II Multi-Objective Optimization")
    print("=" * 65)
    pareto_results = optimize_both_topologies(output_dir="results")
    return pareto_results


def step4_visualize():
    """Step 4: Generate all visualization figures."""
    from src_flyback_forward.visualize import generate_all_figures
    print("\n" + "=" * 65)
    print("STEP 4: Visualization")
    print("=" * 65)
    generate_all_figures(output_dir="figures")


def run_full_pipeline():
    """Execute the complete pipeline."""
    print("=" * 65)
    print("Forward/Flyback Converter ML Multi-Objective Optimization")
    print("=" * 65)
    print("Pipeline: Dataset → ML Training → NSGA-II → Visualization")
    print()

    t_start = time.time()

    # Step 1
    step1_generate_dataset()

    # Step 2
    step2_train_models()

    # Step 3
    step3_optimize()

    # Step 4
    step4_visualize()

    elapsed = time.time() - t_start
    print("\n" + "=" * 65)
    print(f"Pipeline complete! Total time: {elapsed:.1f}s")
    print("=" * 65)
    print("\nOutput directories:")
    print("  data/      — Raw and filtered datasets (CSV)")
    print("  results/   — Trained models, Pareto fronts, JSON reports")
    print("  figures/   — All visualization figures (PNG)")


def main():
    parser = argparse.ArgumentParser(
        description="Forward/Flyback Converter ML Multi-Objective Optimization"
    )
    parser.add_argument(
        "--step", type=int, choices=[1, 2, 3, 4], default=None,
        help="Run specific step: 1=Dataset, 2=Train, 3=Optimize, 4=Visualize"
    )
    parser.add_argument(
        "--samples", type=int, default=2000,
        help="Number of LHS samples per topology (default: 2000)"
    )

    args = parser.parse_args()

    if args.step is None:
        run_full_pipeline()
    elif args.step == 1:
        step1_generate_dataset()
    elif args.step == 2:
        step2_train_models()
    elif args.step == 3:
        step3_optimize()
    elif args.step == 4:
        step4_visualize()


if __name__ == "__main__":
    main()
