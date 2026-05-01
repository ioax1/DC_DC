"""
Machine Learning Surrogate Model Training (Boost Converter)

Trains and compares multiple ML models (Random Forest, XGBoost, Neural Network)
to predict Boost converter performance metrics from design parameters.

The surrogate model replaces the analytical model for fast evaluation
during multi-objective optimization (millisecond-level prediction).
"""

import os
import json
import numpy as np
import pandas as pd
import platform
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.multioutput import MultiOutputRegressor
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error
import xgboost as xgb
import joblib
import warnings
warnings.filterwarnings("ignore")


def _setup_chinese_font():
    """Setup Chinese font for matplotlib (cross-platform)."""
    system = platform.system()
    if system == "Windows":
        candidates = ["Microsoft YaHei", "SimHei", "SimSun"]
    elif system == "Darwin":
        candidates = ["PingFang SC", "Heiti SC"]
    else:
        candidates = ["WenQuanYi Micro Hei", "WenQuanYi Zen Hei",
                       "Noto Sans CJK SC", "Source Han Sans SC"]
    available = {f.name for f in fm.fontManager.ttflist}
    for font in candidates:
        if font in available:
            plt.rcParams["font.sans-serif"] = [font] + plt.rcParams["font.sans-serif"]
            plt.rcParams["axes.unicode_minus"] = False
            return font
    return None


_setup_chinese_font()


# ============================================================
# Configuration (适配Boost变换器)
# ============================================================
FEATURE_COLS = ["L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]
TARGET_LABELS = {
    "efficiency": "效率 (%)",
    "voltage_ripple_pct": "电压纹波 (%)",
    "line_regulation_pct": "电压调整率 (%)",
    "load_regulation_pct": "负载调整率 (%)",
}
FEATURE_LABELS = {
    "L_uH": "电感 L (µH)",
    "C_uF": "电容 C (µF)",
    "Fsw_kHz": "开关频率 (kHz)",
    "R_load": "负载电阻 (Ω)",
    "Vin": "输入电压 (V)",
}

RANDOM_STATE = 42
TEST_SIZE = 0.2


def load_dataset(data_path="data/boost_dataset_clean.csv"):
    """Load and prepare Boost converter dataset (核心修改1：数据集路径)."""
    df = pd.read_csv(data_path)
    print(f"Loaded Boost dataset: {df.shape[0]} samples, {df.shape[1]} columns")

    X = df[FEATURE_COLS].values
    y = df[TARGET_COLS].values

    print(f"Features: {FEATURE_COLS}")
    print(f"Targets:  {TARGET_COLS}")
    return X, y, df


def build_models():
    """Define candidate models (逻辑通用，无需修改)."""
    models = {
        "RandomForest": RandomForestRegressor(
            n_estimators=200,
            max_depth=20,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        "XGBoost": MultiOutputRegressor(
            xgb.XGBRegressor(
                n_estimators=200,
                max_depth=8,
                learning_rate=0.1,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=RANDOM_STATE,
                verbosity=0,
            )
        ),
        "GradientBoosting": MultiOutputRegressor(
            GradientBoostingRegressor(
                n_estimators=200,
                max_depth=8,
                learning_rate=0.1,
                subsample=0.8,
                random_state=RANDOM_STATE,
            )
        ),
        "NeuralNetwork": MLPRegressor(
            hidden_layer_sizes=(128, 64, 32),
            activation="relu",
            solver="adam",
            max_iter=500,
            early_stopping=True,
            validation_fraction=0.1,
            random_state=RANDOM_STATE,
        ),
    }
    return models


def train_and_evaluate(X, y, output_dir="results"):
    """
    Train all models, evaluate, and save results (适配Boost命名).

    Returns
    -------
    dict : Model comparison results
    best_model : Best trained model
    scaler : Feature scaler
    """
    os.makedirs(output_dir, exist_ok=True)

    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE
    )
    print(f"Train: {X_train.shape[0]}, Test: {X_test.shape[0]}")

    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Train and evaluate each model
    models = build_models()
    results = {}
    trained_models = {}

    for name, model in models.items():
        print(f"\n--- Training {name} (Boost) ---")  # 核心修改2：标注Boost

        # Neural network needs scaled input; tree models don't but it doesn't hurt
        model.fit(X_train_scaled, y_train)
        y_pred = model.predict(X_test_scaled)

        # Per-target metrics
        target_metrics = {}
        for i, target in enumerate(TARGET_COLS):
            r2 = r2_score(y_test[:, i], y_pred[:, i])
            mae = mean_absolute_error(y_test[:, i], y_pred[:, i])
            rmse = np.sqrt(mean_squared_error(y_test[:, i], y_pred[:, i]))
            target_metrics[target] = {"R2": r2, "MAE": mae, "RMSE": rmse}
            print(f"  {target:25s}: R²={r2:.4f}, MAE={mae:.4f}, RMSE={rmse:.4f}")

        # Overall metrics
        r2_avg = np.mean([m["R2"] for m in target_metrics.values()])
        mae_avg = np.mean([m["MAE"] for m in target_metrics.values()])

        results[name] = {
            "per_target": target_metrics,
            "R2_avg": r2_avg,
            "MAE_avg": mae_avg,
        }
        trained_models[name] = model
        print(f"  Average R²: {r2_avg:.4f}")

    # Find best model
    best_name = max(results, key=lambda k: results[k]["R2_avg"])
    best_model = trained_models[best_name]
    print(f"\n{'='*60}")
    print(f"Best Boost model: {best_name} (avg R² = {results[best_name]['R2_avg']:.4f})")  # 标注Boost
    print(f"{'='*60}")

    # 核心修改3：保存Boost专用模型
    joblib.dump(best_model, os.path.join(output_dir, "best_boost_model.pkl"))
    joblib.dump(scaler, os.path.join(output_dir, "boost_scaler.pkl"))
    print(f"Saved: best_boost_model.pkl, boost_scaler.pkl")

    # 核心修改4：保存Boost专用结果
    results_serializable = {}
    for name, res in results.items():
        results_serializable[name] = {
            "R2_avg": float(res["R2_avg"]),
            "MAE_avg": float(res["MAE_avg"]),
            "per_target": {
                t: {k: float(v) for k, v in m.items()}
                for t, m in res["per_target"].items()
            },
        }
    with open(os.path.join(output_dir, "boost_model_comparison.json"), "w") as f:
        json.dump(results_serializable, f, indent=2)

    # Generate comparison plots (适配Boost命名)
    plot_model_comparison(results, output_dir)
    plot_prediction_scatter(best_name, best_model, scaler, X_test, y_test, output_dir)
    plot_feature_importance(best_name, trained_models, scaler, X_train_scaled, y_train, output_dir)

    return results, best_model, scaler


def plot_model_comparison(results, output_dir):
    """Bar chart comparing model R² scores (Boost版本)."""
    fig, ax = plt.subplots(figsize=(10, 6))

    model_names = list(results.keys())
    x = np.arange(len(TARGET_COLS))
    width = 0.18

    for i, name in enumerate(model_names):
        r2_values = [results[name]["per_target"][t]["R2"] for t in TARGET_COLS]
        bars = ax.bar(x + i * width, r2_values, width, label=name, alpha=0.85)
        for bar, val in zip(bars, r2_values):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.005,
                    f"{val:.3f}", ha="center", va="bottom", fontsize=7)

    ax.set_xlabel("目标指标", fontsize=12)
    ax.set_ylabel("R²得分", fontsize=12)
    ax.set_title("Boost变换器代理模型对比 — 各目标R²得分", fontsize=14)  # 核心修改：标注Boost
    ax.set_xticks(x + width * (len(model_names) - 1) / 2)
    ax.set_xticklabels([TARGET_LABELS[t] for t in TARGET_COLS], fontsize=10)
    ax.legend(fontsize=10)
    ax.set_ylim(0.9, 1.005)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Boost_模型对比R2.png"), dpi=150)  # 命名适配
    plt.close()
    print(f"Saved: Boost_模型对比R2.png")


def plot_prediction_scatter(model_name, model, scaler, X_test, y_test, output_dir):
    """Scatter plot: predicted vs actual for best Boost model."""
    X_test_scaled = scaler.transform(X_test)
    y_pred = model.predict(X_test_scaled)

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    axes = axes.flatten()

    for i, (target, label) in enumerate(zip(TARGET_COLS, TARGET_LABELS.values())):
        ax = axes[i]
        ax.scatter(y_test[:, i], y_pred[:, i], alpha=0.4, s=15, edgecolors="none")

        # Perfect prediction line
        vmin = min(y_test[:, i].min(), y_pred[:, i].min())
        vmax = max(y_test[:, i].max(), y_pred[:, i].max())
        ax.plot([vmin, vmax], [vmin, vmax], "r--", linewidth=1.5, label="理想值")

        r2 = r2_score(y_test[:, i], y_pred[:, i])
        ax.set_xlabel(f"实际值 {label}", fontsize=11)
        ax.set_ylabel(f"预测值 {label}", fontsize=11)
        ax.set_title(f"{label} (R²={r2:.4f})", fontsize=12)
        ax.legend(fontsize=9)
        ax.grid(alpha=0.3)

    fig.suptitle(f"Boost最优模型：{model_name} — 预测值 vs 实际值", fontsize=14, y=1.01)  # 标注Boost
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Boost_预测散点图.png"), dpi=150, bbox_inches="tight")  # 命名适配
    plt.close()
    print(f"Saved: Boost_预测散点图.png")


def plot_feature_importance(best_name, trained_models, scaler, X_train_scaled, y_train, output_dir):
    """Feature importance plot (for tree-based models, Boost版本)."""
    # Use RandomForest for feature importance (always available, multi-output native)
    rf_model = trained_models.get("RandomForest")
    if rf_model is None:
        return

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    axes = axes.flatten()

    for i, (target, label) in enumerate(zip(TARGET_COLS, TARGET_LABELS.values())):
        ax = axes[i]
        importances = rf_model.estimators_[0].feature_importances_ if hasattr(rf_model, "estimators_") else None

        # For multi-output RF, get per-target importance
        if hasattr(rf_model, "estimators_"):
            # RandomForestRegressor with multi-output natively
            # Access the forest for each output
            importances = np.zeros(len(FEATURE_COLS))
            for tree in rf_model.estimators_:
                importances += tree.feature_importances_
            importances /= len(rf_model.estimators_)

        if importances is not None:
            sorted_idx = np.argsort(importances)
            ax.barh(range(len(FEATURE_COLS)), importances[sorted_idx], alpha=0.8)
            ax.set_yticks(range(len(FEATURE_COLS)))
            ax.set_yticklabels([FEATURE_LABELS[FEATURE_COLS[j]] for j in sorted_idx], fontsize=10)
            ax.set_xlabel("重要性得分", fontsize=11)
            ax.set_title(f"Boost特征重要性 — {label}", fontsize=12)  # 标注Boost
            ax.grid(axis="x", alpha=0.3)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Boost_特征重要性.png"), dpi=150)  # 命名适配
    plt.close()
    print(f"Saved: Boost_特征重要性.png")

# ============================================================
# 核心新增：主程序需要的 train_models 统一接口函数
# ============================================================
def train_models(data_path="data/boost_dataset_clean.csv", output_dir="results"):
    """
    主程序调用的统一接口函数（适配main.py的导入和调用逻辑）
    封装：加载数据集 → 训练模型 → 输出结果 的完整流程
    """
    # 1. 加载Boost数据集
    X, y, df = load_dataset(data_path)
    
    # 2. 训练并评估模型（复用你原有的核心逻辑）
    results, best_model, scaler = train_and_evaluate(X, y, output_dir)
    
    # 3. 打印最终汇总（保持和你原有测试代码一致的输出）
    print("\n--- Boost Model Final Summary ---")
    for name, res in results.items():
        print(f"  {name:20s}: avg R²={res['R2_avg']:.4f}, avg MAE={res['MAE_avg']:.4f}")
    
    # 4. 返回核心结果（可选，主程序不需要但保留扩展性）
    return best_model, scaler

# ============================================================
# 原有测试代码（保持不变）
# ============================================================
if __name__ == "__main__":
    # Load Boost dataset (核心修改：路径适配)
    X, y, df = load_dataset("data/boost_dataset_clean.csv")

    # Train and evaluate Boost models
    results, best_model, scaler = train_and_evaluate(X, y, output_dir="results")

    print("\n--- Boost Model Final Summary ---")  # 标注Boost
    for name, res in results.items():
        print(f"  {name:20s}: avg R²={res['R2_avg']:.4f}, avg MAE={res['MAE_avg']:.4f}")