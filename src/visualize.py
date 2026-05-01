"""
Visualization Module for Buck Converter ML Optimization

Generates publication-quality figures for analysis and papers:
    - Dataset distribution & correlation
    - Parameter sensitivity analysis
    - Pareto front visualization
    - Optimization comparison (baseline vs optimized)
    - Loss breakdown
"""

import os
import json
import platform
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
from matplotlib.gridspec import GridSpec
from src.circuit_model import BuckConverter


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

# Style
plt.rcParams.update({
    "font.size": 12,
    "axes.titlesize": 14,
    "axes.labelsize": 12,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.dpi": 150,
})

FEATURE_COLS = ["L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
FEATURE_LABELS = {
    "L_uH": "电感 L (µH)",
    "C_uF": "电容 C (µF)",
    "Fsw_kHz": "开关频率 (kHz)",
    "R_load": "负载电阻 (Ω)",
    "Vin": "输入电压 (V)",
}
TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]
TARGET_LABELS = {
    "efficiency": "效率 (%)",
    "voltage_ripple_pct": "电压纹波 (%)",
    "line_regulation_pct": "电压调整率 (%)",
    "load_regulation_pct": "负载调整率 (%)",
}


def plot_dataset_distributions(df, output_dir="figures"):
    """Plot distributions of features and targets."""
    os.makedirs(output_dir, exist_ok=True)

    # Feature distributions
    fig, axes = plt.subplots(1, 5, figsize=(20, 4))
    for i, col in enumerate(FEATURE_COLS):
        axes[i].hist(df[col], bins=40, alpha=0.7, color="steelblue", edgecolor="white")
        axes[i].set_xlabel(FEATURE_LABELS[col])
        axes[i].set_ylabel("频次")
        axes[i].set_title(f"{FEATURE_LABELS[col]}分布")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "特征分布图.png"), dpi=150)
    plt.close()

    # Target distributions
    fig, axes = plt.subplots(1, 4, figsize=(18, 4))
    colors = ["#2ecc71", "#e74c3c", "#3498db", "#f39c12"]
    for i, col in enumerate(TARGET_COLS):
        axes[i].hist(df[col], bins=40, alpha=0.7, color=colors[i], edgecolor="white")
        axes[i].set_xlabel(TARGET_LABELS[col])
        axes[i].set_ylabel("频次")
        axes[i].set_title(f"{TARGET_LABELS[col]}分布")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "目标分布图.png"), dpi=150)
    plt.close()
    print("Saved: feature_distributions.png, target_distributions.png")


def plot_correlation_heatmap(df, output_dir="figures"):
    """Correlation heatmap between features and targets."""
    os.makedirs(output_dir, exist_ok=True)

    cols = FEATURE_COLS + TARGET_COLS
    labels = [FEATURE_LABELS.get(c, TARGET_LABELS.get(c, c)) for c in cols]

    corr = df[cols].corr()

    fig, ax = plt.subplots(figsize=(12, 10))
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r",
                center=0, vmin=-1, vmax=1, square=True,
                xticklabels=labels, yticklabels=labels, ax=ax)
    ax.set_title("特征-目标相关性矩阵", fontsize=14, pad=15)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "相关性热力图.png"), dpi=150)
    plt.close()
    print("Saved: correlation_heatmap.png")


def plot_parameter_sensitivity(df, output_dir="figures"):
    """
    Scatter plots showing how each parameter affects each target.
    5 features × 4 targets = 20 subplots.
    """
    os.makedirs(output_dir, exist_ok=True)

    fig, axes = plt.subplots(4, 5, figsize=(25, 18))

    for i, target in enumerate(TARGET_COLS):
        for j, feature in enumerate(FEATURE_COLS):
            ax = axes[i][j]
            scatter = ax.scatter(df[feature], df[target], alpha=0.15, s=8,
                                 c=df["efficiency"], cmap="viridis", edgecolors="none")
            ax.set_xlabel(FEATURE_LABELS[feature], fontsize=9)
            ax.set_ylabel(TARGET_LABELS[target], fontsize=9)
            ax.grid(alpha=0.2)

            if i == 0:
                ax.set_title(FEATURE_LABELS[feature], fontsize=11, fontweight="bold")

    fig.suptitle("参数灵敏度分析", fontsize=16, y=1.01)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "参数灵敏度分析.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("Saved: parameter_sensitivity.png")


def plot_pareto_front(pareto_df, output_dir="figures"):
    """Visualize Pareto front in 2D projections."""
    os.makedirs(output_dir, exist_ok=True)

    if pareto_df is None or len(pareto_df) == 0:
        print("No Pareto data to plot.")
        return

    # Use analytical values if available
    eff_col = "analytical_efficiency" if "analytical_efficiency" in pareto_df.columns else "pred_efficiency"
    rip_col = "analytical_ripple_pct" if "analytical_ripple_pct" in pareto_df.columns else "pred_ripple_pct"
    line_col = "analytical_line_reg_pct" if "analytical_line_reg_pct" in pareto_df.columns else "pred_line_reg_pct"
    load_col = "analytical_load_reg_pct" if "analytical_load_reg_pct" in pareto_df.columns else "pred_load_reg_pct"

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))

    # Efficiency vs Ripple
    ax = axes[0]
    sc = ax.scatter(pareto_df[eff_col], pareto_df[rip_col],
                    c=pareto_df["Fsw_kHz"], cmap="plasma", s=30, alpha=0.7, edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("效率 (%)")
    ax.set_ylabel("电压纹波 (%)")
    ax.set_title("Pareto前沿：效率 vs 纹波")
    plt.colorbar(sc, ax=ax, label="开关频率 (kHz)")
    ax.grid(alpha=0.3)

    # Efficiency vs Line Regulation
    ax = axes[1]
    sc = ax.scatter(pareto_df[eff_col], pareto_df[line_col],
                    c=pareto_df["L_uH"], cmap="viridis", s=30, alpha=0.7, edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("效率 (%)")
    ax.set_ylabel("电压调整率 (%)")
    ax.set_title("Pareto前沿：效率 vs 电压调整率")
    plt.colorbar(sc, ax=ax, label="电感 (µH)")
    ax.grid(alpha=0.3)

    # Ripple vs Load Regulation
    ax = axes[2]
    sc = ax.scatter(pareto_df[rip_col], pareto_df[load_col],
                    c=pareto_df["C_uF"], cmap="coolwarm", s=30, alpha=0.7, edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("电压纹波 (%)")
    ax.set_ylabel("负载调整率 (%)")
    ax.set_title("Pareto前沿：纹波 vs 负载调整率")
    plt.colorbar(sc, ax=ax, label="电容 (µF)")
    ax.grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Pareto前沿.png"), dpi=150)
    plt.close()
    print("Saved: pareto_front.png")


def plot_optimization_comparison(output_dir="figures"):
    """Compare baseline design vs optimized solutions."""
    os.makedirs(output_dir, exist_ok=True)

    # Load top solutions
    top_path = os.path.join("results", "top_solutions.json")
    if not os.path.exists(top_path):
        print(f"Not found: {top_path}, skipping comparison plot.")
        return

    with open(top_path, "r") as f:
        top = json.load(f)

    # Prepare data
    categories = ["效率 (%)", "纹波 (%)\n(×10)", "电压调整率 (%)\n(×10)", "负载调整率 (%)\n(×10)"]

    baseline = top.get("baseline", {})
    best_eff = top.get("best_efficiency", {})
    best_bal = top.get("best_balanced", {})

    def get_vals(d):
        eff = d.get("efficiency", d.get("analytical_efficiency", 0))
        rip = d.get("voltage_ripple_pct", d.get("analytical_ripple_pct", 0)) * 10
        line = d.get("line_regulation_pct", d.get("analytical_line_reg_pct", 0)) * 10
        load = d.get("load_regulation_pct", d.get("analytical_load_reg_pct", 0)) * 10
        return [eff, rip, line, load]

    baseline_vals = get_vals(baseline)
    best_eff_vals = get_vals(best_eff)
    best_bal_vals = get_vals(best_bal)

    x = np.arange(len(categories))
    width = 0.25

    fig, ax = plt.subplots(figsize=(12, 6))
    bars1 = ax.bar(x - width, baseline_vals, width, label="基准设计", color="#95a5a6", alpha=0.85)
    bars2 = ax.bar(x, best_eff_vals, width, label="最优效率方案", color="#2ecc71", alpha=0.85)
    bars3 = ax.bar(x + width, best_bal_vals, width, label="最优平衡方案", color="#3498db", alpha=0.85)

    # Add value labels
    for bars in [bars1, bars2, bars3]:
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + 0.3,
                    f"{height:.2f}", ha="center", va="bottom", fontsize=8)

    ax.set_ylabel("数值", fontsize=12)
    ax.set_title("优化结果对比：基准设计 vs 优化方案", fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=11)
    ax.legend(fontsize=11)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "优化前后对比.png"), dpi=150)
    plt.close()
    print("Saved: optimization_comparison.png")


def plot_loss_breakdown(output_dir="figures"):
    """Pie chart of loss breakdown for baseline and optimized designs."""
    os.makedirs(output_dir, exist_ok=True)

    top_path = os.path.join("results", "top_solutions.json")
    if not os.path.exists(top_path):
        print(f"Not found: {top_path}, skipping loss breakdown.")
        return

    with open(top_path, "r") as f:
        top = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    designs = [
        ("基准设计", 48, 24, 100e-6, 51e-6, 20e3, 10),
    ]

    # Add best balanced if available
    best_bal = top.get("best_balanced", {})
    if best_bal:
        designs.append((
            "优化方案（平衡型）",
            best_bal.get("Vin", 48),
            24,
            best_bal.get("L_uH", 100) * 1e-6,
            best_bal.get("C_uF", 51) * 1e-6,
            best_bal.get("Fsw_kHz", 20) * 1e3,
            best_bal.get("R_load", 10),
        ))

    colors = ["#e74c3c", "#f39c12", "#9b59b6", "#2ecc71", "#3498db", "#1abc9c"]

    for i, (title, Vin, Vout, L, C, Fsw, R) in enumerate(designs):
        if i >= 2:
            break
        conv = BuckConverter(Vin=Vin, Vout_target=Vout, L=L, C=C, Fsw=Fsw, R_load=R)
        breakdown = conv.loss_breakdown()

        labels = list(breakdown.keys())
        values = list(breakdown.values())
        total = sum(values)

        ax = axes[i]
        wedges, texts, autotexts = ax.pie(
            values, labels=None, autopct=lambda pct: f"{pct:.1f}%\n({pct*total/100:.3f}W)",
            colors=colors, startangle=90, pctdistance=0.75,
            textprops={"fontsize": 8}
        )
        ax.legend(labels, loc="lower center", bbox_to_anchor=(0.5, -0.15),
                  ncol=2, fontsize=9)
        ax.set_title(f"{title}\n总损耗: {total:.3f}W，效率 η={conv.efficiency():.1f}%",
                     fontsize=12, pad=10)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "损耗分解对比.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("Saved: loss_breakdown.png")


def plot_pareto_3d(pareto_df, output_dir="figures"):
    """3D scatter of Pareto front."""
    os.makedirs(output_dir, exist_ok=True)

    if pareto_df is None or len(pareto_df) == 0:
        return

    eff_col = "analytical_efficiency" if "analytical_efficiency" in pareto_df.columns else "pred_efficiency"
    rip_col = "analytical_ripple_pct" if "analytical_ripple_pct" in pareto_df.columns else "pred_ripple_pct"
    line_col = "analytical_line_reg_pct" if "analytical_line_reg_pct" in pareto_df.columns else "pred_line_reg_pct"

    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection="3d")

    sc = ax.scatter(pareto_df[eff_col], pareto_df[rip_col], pareto_df[line_col],
                    c=pareto_df[eff_col], cmap="viridis", s=25, alpha=0.7)

    ax.set_xlabel("效率 (%)", fontsize=11)
    ax.set_ylabel("电压纹波 (%)", fontsize=11)
    ax.set_zlabel("电压调整率 (%)", fontsize=11)
    ax.set_title("Pareto前沿三维视图", fontsize=14)
    plt.colorbar(sc, ax=ax, label="效率 (%)", shrink=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Pareto前沿3D.png"), dpi=150)
    plt.close()
    print("Saved: pareto_front_3d.png")


def generate_all_figures(data_path="data/dataset_clean.csv",
                         pareto_path="results/pareto_front.csv",
                         output_dir="figures"):
    """Generate all visualization figures."""
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n{'='*60}")
    print("Generating All Figures")
    print(f"{'='*60}")

    # Load dataset
    df = pd.read_csv(data_path)
    print(f"Loaded dataset: {len(df)} samples")

    # Dataset analysis plots
    plot_dataset_distributions(df, output_dir)
    plot_correlation_heatmap(df, output_dir)
    plot_parameter_sensitivity(df, output_dir)

    # Pareto front plots
    pareto_df = None
    if os.path.exists(pareto_path):
        pareto_df = pd.read_csv(pareto_path)
        print(f"Loaded Pareto front: {len(pareto_df)} solutions")
        plot_pareto_front(pareto_df, output_dir)
        plot_pareto_3d(pareto_df, output_dir)

    # Comparison plots
    plot_optimization_comparison(output_dir)
    plot_loss_breakdown(output_dir)

    print(f"\nAll figures saved to: {output_dir}/")


if __name__ == "__main__":
    generate_all_figures()
