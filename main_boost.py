import os
import sys
import time
import argparse
import numpy as np
import pandas as pd

# 创建必要目录
for dir_name in ["data", "results", "figures"]:
    if not os.path.exists(dir_name):
        os.makedirs(dir_name)

# ============================================================
# 核心修复：适配Jupyter的路径获取函数
# ============================================================
def get_current_dir():
    """
    兼容Jupyter和普通.py文件的路径获取
    - Jupyter环境：返回当前工作目录
    - 普通文件：返回文件所在目录
    """
    try:
        # 普通.py文件：使用__file__
        current_dir = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        # Jupyter环境：使用当前工作目录
        current_dir = os.getcwd()
    return current_dir

# 获取当前目录并添加到Python路径
CURRENT_DIR = get_current_dir()
sys.path.append(CURRENT_DIR)

# 定义各步骤函数
def step1_generate_dataset():
    print("STEP 1: Dataset Generation (Analytical Model + LHS Sampling)")
    print("=" * 70)
    from src_boost.generate_dataset import generate_dataset
    df = generate_dataset(n_samples=2000, seed=42, output_dir="data")
    print(f"\n✓ Dataset generated: {len(df)} valid samples → data/boost_dataset_clean.csv")

def step2_train_models():
    print("\n" + "=" * 70)
    print("STEP 2: ML Surrogate Model Training & Comparison")
    print("=" * 70)
    try:
        from src_boost.train_model import train_models
        # 调用train_models函数（参数和你的train_model.py完全匹配）
        train_models(data_path="data/boost_dataset_clean.csv", output_dir="results")
        print("\n✓ Models trained. Best model saved → results/best_boost_model.pkl")
    except ImportError as e:
        print(f"\n❌ Import Error: {e}")
        print("🔍 排查建议：")
        print("   1. 检查src_boost/train_model.py是否有train_models函数")
        print("   2. 检查函数名是否拼写正确（train_models，不是train_model）")
        print("   3. 确保src_boost目录下有__init__.py文件（空文件即可）")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Training Error: {e}")
        sys.exit(1)

def step3_optimize():
    print("\n" + "=" * 70)
    print("STEP 3: NSGA-II Multi-Objective Optimization")
    print("=" * 70)
    try:
        from src_boost.optimize import load_surrogate_model, run_optimization
        model, scaler = load_surrogate_model()
        pareto_df = run_optimization(model, scaler, output_dir="results")
        print(f"\n✓ Optimization complete. {len(pareto_df)} Pareto solutions → results/boost_pareto_front.csv")
    except ImportError as e:
        print(f"\n❌ Import Error: {e}")
        print("🔍 排查建议：检查src_boost/optimize.py是否存在，且有load_surrogate_model/run_optimization函数")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Optimization Error: {e}")
        sys.exit(1)

def step4_visualize():
    print("\n" + "=" * 70)
    print("STEP 4: Visualization")
    print("=" * 70)
    try:
        from src_boost.visualize import generate_all_figures
        generate_all_figures(
            data_path="data/boost_dataset_clean.csv",
            pareto_path="results/boost_pareto_front.csv",
            output_dir="figures"
        )
        print("\n✓ All figures saved → figures/")
    except ImportError as e:
        print(f"\n❌ Import Error: {e}")
        print("🔍 排查建议：检查src_boost/visualize.py是否存在，且有generate_all_figures函数")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Visualization Error: {e}")
        sys.exit(1)

def main():
    # 解析命令行参数（适配Jupyter，忽略未知参数）
    parser = argparse.ArgumentParser(description="Boost DC-DC Converter — ML-Based Multi-Objective Optimization")
    parser.add_argument("--step", type=int, default=0,
                        help="Run specific step (1-4). 0 = run all.")
    parser.add_argument("--samples", type=int, default=2000,
                        help="Number of LHS samples for dataset generation.")
    # 修复Jupyter中argparse的bug：如果没有命令行参数，不报错
    try:
        args, unknown = parser.parse_known_args()
    except:
        # Jupyter环境：使用默认参数
        args = argparse.Namespace(step=0, samples=2000)

    # 记录开始时间
    t_start = time.time()

    # 打印Boost转换器基础信息
    print("=" * 70)
    print("  Boost DC-DC Converter — ML-Based Multi-Objective Optimization")
    print("=" * 70)
    print(f"  Target: Vin=12V → Vout=24V, MOSFET=IPD320N20N3 (Boost适配)")
    print(f"  Objectives: Efficiency (↑), Ripple (↓), Line Regulation (↓), Load Regulation (↓)")
    print(f"  Method: Analytical Model + LHS + ML Surrogate + NSGA-II")
    print("=" * 70)

    # 按参数执行对应步骤
    if args.step == 0 or args.step == 1:
        step1_generate_dataset()

    if args.step == 0 or args.step == 2:
        # 检查数据集是否存在
        if not os.path.exists("data/boost_dataset_clean.csv"):
            print("\n❌ Error: Dataset not found! Run step 1 first (python main.py --step 1)")
            sys.exit(1)
        step2_train_models()

    if args.step == 0 or args.step == 3:
        # 检查模型是否存在
        if not os.path.exists("results/best_boost_model.pkl"):
            print("\n❌ Error: Model not found! Run step 2 first (python main.py --step 2)")
            sys.exit(1)
        step3_optimize()

    if args.step == 0 or args.step == 4:
        # 检查数据集和帕累托解是否存在
        if not os.path.exists("data/boost_dataset_clean.csv") or not os.path.exists("results/boost_pareto_front.csv"):
            print("\n❌ Error: Dataset/Pareto solutions not found! Run steps 1-3 first")
            sys.exit(1)
        step4_visualize()

    # 计算总耗时并打印输出文件清单
    elapsed = time.time() - t_start
    print(f"\n{'=' * 70}")
    print(f"  Pipeline complete! Total time: {elapsed:.1f}s")
    print(f"{'=' * 70}")
    print(f"\nOutput files (Boost Converter):")
    print(f"  data/boost_dataset_clean.csv  — {args.samples}+ Boost converter samples")
    print(f"  results/best_boost_model.pkl  — Trained Boost surrogate model")
    print(f"  results/boost_pareto_front.csv— Boost Pareto-optimal solutions")
    print(f"  results/boost_top_solutions.json — Top Boost recommended designs")
    print(f"  results/boost_model_comparison.json — Boost ML model comparison")
    print(f"  figures/Boost_*.png          — Boost visualization figures")

if __name__ == "__main__":
    main()