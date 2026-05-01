"""
Machine Learning Surrogate Model Training

Trains and compares multiple ML models (RF, XGBoost, GBM, NN) to predict
forward/flyback converter performance from design parameters.

The surrogate model replaces the analytical model for fast evaluation
during multi-objective optimization.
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
# Configuration
# ============================================================
# Forward converter features
FORWARD_FEATURE_COLS = ["N", "L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
# Flyback converter features
FLYBACK_FEATURE_COLS = ["N", "Lm_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]

TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]

TARGET_LABELS = {
    "efficiency": "效率 (%)",
    "voltage_ripple_pct": "电压纹波 (%)",
    "line_regulation_pct": "电压调整率 (%)",
    "load_regulation_pct": "负载调整率 (%)",
}

FEATURE_LABELS = {
    "N": "匝比 N₂/N₁",
    "L_uH": "输出电感 L (µH)",
    "Lm_uH": "励磁电感 Lm (µH)",
    "C_uF": "输出电容 C (µF)",
    "Fsw_kHz": "开关频率 (kHz)",
    "R_load": "负载电阻 (Ω)",
    "Vin": "输入电压 (V)",
}

RANDOM_STATE = 42
TEST_SIZE = 0.2


def load_dataset(data_path, topology="forward"):
    """Load and prepare dataset for a specific topology."""
    df = pd.read_csv(data_path)
    print(f"Loaded [{topology}] dataset: {df.shape[0]} samples, {df.shape[1]} columns")

    if topology == "forward":
        feature_cols = FORWARD_FEATURE_COLS
    else:
        feature_cols = FLYBACK_FEATURE_COLS

    X = df[feature_cols].values
    y = df[TARGET_COLS].values

    print(f"  Features: {feature_cols}")
    print(f"  Targets:  {TARGET_COLS}")
    return X, y, df, feature_cols


def build_models():
    """Define candidate surrogate models."""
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


def train_and_evaluate(X, y, feature_cols, topology="forward", output_dir="results"):
    """
    Train all models, evaluate, and save results.

    Returns
    -------
    dict, best_model, scaler
    """
    topo_dir = os.path.join(output_dir, topology)
    os.makedirs(topo_dir, exist_ok=True)

    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE
    )
    print(f"\n[{topology}] Train: {X_train.shape[0]}, Test: {X_test.shape[0]}")

    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Train and evaluate each model
    models = build_models()
    results = {}
    trained_models = {}

    for name, model in models.items():
        print(f"\n  --- Training {name} ---")
        model.fit(X_train_scaled, y_train)
        y_pred = model.predict(X_test_scaled)

        # Per-target metrics
        target_metrics = {}
        for i, target in enumerate(TARGET_COLS):
            r2 = r2_score(y_test[:, i], y_pred[:, i])
            mae = mean_absolute_error(y_test[:, i], y_pred[:, i])
            rmse = np.sqrt(mean_squared_error(y_test[:, i], y_pred[:, i]))
            target_metrics[target] = {"R2": r2, "MAE": mae, "RMSE": rmse}
            print(f"    {target:25s}: R²={r2:.4f}, MAE={mae:.4f}, RMSE={rmse:.4f}")

        r2_avg = np.mean([m["R2"] for m in target_metrics.values()])
        mae_avg = np.mean([m["MAE"] for m in target_metrics.values()])

        results[name] = {
            "per_target": target_metrics,
            "R2_avg": r2_avg,
            "MAE_avg": mae_avg,
        }
        trained_models[name] = model
        print(f"    Average R²: {r2_avg:.4f}")

    # Find best model
    best_name = max(results, key=lambda k: results[k]["R2_avg"])
    best_model = trained_models[best_name]
    print(f"\n  Best model [{topology}]: {best_name} (avg R² = {results[best_name]['R2_avg']:.4f})")

    # Save
    joblib.dump(best_model, os.path.join(topo_dir, "best_model.pkl"))
    joblib.dump(scaler, os.path.join(topo_dir, "scaler.pkl"))

    # Save results JSON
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
    with open(os.path.join(topo_dir, "model_comparison.json"), "w") as f:
        json.dump(results_serializable, f, indent=2, ensure_ascii=False)

    # Generate plots
    plot_model_comparison(results, feature_cols, topology, topo_dir)
    plot_prediction_scatter(best_name, best_model, scaler, X_test, y_test, topology, topo_dir)
    plot_feature_importance(trained_models, feature_cols, topology, topo_dir)

    return results, best_model, scaler


def plot_model_comparison(results, feature_cols, topology, output_dir):
    """Bar chart comparing model R² scores."""
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"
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
    ax.set_title(f"{topo_cn} — 代理模型R²对比", fontsize=14)
    ax.set_xticks(x + width * (len(model_names) - 1) / 2)
    ax.set_xticklabels([TARGET_LABELS[t] for t in TARGET_COLS], fontsize=10)
    ax.legend(fontsize=9)
    ax.set_ylim(0.85, 1.005)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"模型对比R2_{topology}.png"), dpi=150)
    plt.close()
    print(f"  Saved: 模型对比R2_{topology}.png")


def plot_prediction_scatter(model_name, model, scaler, X_test, y_test, topology, output_dir):
    """Scatter plot: predicted vs actual for best model."""
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"
    X_test_scaled = scaler.transform(X_test)
    y_pred = model.predict(X_test_scaled)

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    axes = axes.flatten()

    for i, (target, label) in enumerate(zip(TARGET_COLS, TARGET_LABELS.values())):
        ax = axes[i]
        ax.scatter(y_test[:, i], y_pred[:, i], alpha=0.4, s=15, edgecolors="none")
        vmin = min(y_test[:, i].min(), y_pred[:, i].min())
        vmax = max(y_test[:, i].max(), y_pred[:, i].max())
        ax.plot([vmin, vmax], [vmin, vmax], "r--", linewidth=1.5, label="理想值")
        r2 = r2_score(y_test[:, i], y_pred[:, i])
        ax.set_xlabel(f"实际值 {label}", fontsize=11)
        ax.set_ylabel(f"预测值 {label}", fontsize=11)
        ax.set_title(f"{label} (R²={r2:.4f})", fontsize=12)
        ax.legend(fontsize=9)
        ax.grid(alpha=0.3)

    fig.suptitle(f"{topo_cn} — {model_name} 预测值 vs 实际值", fontsize=14, y=1.01)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"预测散点图_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: 预测散点图_{topology}.png")


def plot_feature_importance(trained_models, feature_cols, topology, output_dir):
    """Feature importance plot using RandomForest."""
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"
    rf_model = trained_models.get("RandomForest")
    if rf_model is None:
        return

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    axes = axes.flatten()

    for i, (target, label) in enumerate(zip(TARGET_COLS, TARGET_LABELS.values())):
        ax = axes[i]
        # RandomForest multi-output: average over all trees
        importances = np.zeros(len(feature_cols))
        for tree in rf_model.estimators_:
            importances += tree.feature_importances_
        importances /= len(rf_model.estimators_)

        sorted_idx = np.argsort(importances)
        feature_labels_sorted = [FEATURE_LABELS.get(feature_cols[j], feature_cols[j]) for j in sorted_idx]
        ax.barh(range(len(feature_cols)), importances[sorted_idx], alpha=0.8)
        ax.set_yticks(range(len(feature_cols)))
        ax.set_yticklabels(feature_labels_sorted, fontsize=10)
        ax.set_xlabel("重要性得分", fontsize=11)
        ax.set_title(f"特征重要性 — {label}", fontsize=12)
        ax.grid(axis="x", alpha=0.3)

    fig.suptitle(f"{topo_cn} — 特征重要性分析", fontsize=14, y=1.01)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"特征重要性_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: 特征重要性_{topology}.png")


def train_both_topologies(output_dir="results"):
    """Train surrogate models for both forward and flyback converters."""
    all_results = {}

    # Forward
    print(f"\n{'='*65}")
    print("Training Forward Converter Surrogate Models")
    print(f"{'='*65}")
    X_fwd, y_fwd, df_fwd, fwd_cols = load_dataset("data/forward_clean.csv", "forward")
    res_fwd, model_fwd, scaler_fwd = train_and_evaluate(
        X_fwd, y_fwd, fwd_cols, "forward", output_dir)
    all_results["forward"] = res_fwd

    # Flyback
    print(f"\n{'='*65}")
    print("Training Flyback Converter Surrogate Models")
    print(f"{'='*65}")
    X_flb, y_flb, df_flb, flb_cols = load_dataset("data/flyback_clean.csv", "flyback")
    res_flb, model_flb, scaler_flb = train_and_evaluate(
        X_flb, y_flb, flb_cols, "flyback", output_dir)
    all_results["flyback"] = res_flb

    return all_results


if __name__ == "__main__":
    all_results = train_both_topologies(output_dir="results")
    print("\n--- Final Summary ---")
    for topo, results in all_results.items():
        print(f"\n[{topo}]")
        for name, res in results.items():
            print(f"  {name:20s}: avg R²={res['R2_avg']:.4f}, avg MAE={res['MAE_avg']:.4f}")
