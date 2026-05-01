"""
Visualization Module for Forward/Flyback Converter ML Optimization

Generates publication-quality figures:
    - Dataset distribution & correlation (per topology)
    - Parameter sensitivity analysis
    - Pareto front visualization (2D & 3D)
    - Optimization comparison (baseline vs optimized)
    - Loss breakdown comparison
    - Forward vs Flyback topology comparison
"""

import os
import json
import platform
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
from src_flyback_forward.circuit_model import ForwardConverter, FlybackConverter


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

plt.rcParams.update({
    "font.size": 12,
    "axes.titlesize": 14,
    "axes.labelsize": 12,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.dpi": 150,
})

FORWARD_FEATURE_COLS = ["N", "L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
FLYBACK_FEATURE_COLS = ["N", "Lm_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]

FEATURE_LABELS = {
    "N": "匝比 N₂/N₁",
    "L_uH": "输出电感 (µH)",
    "Lm_uH": "励磁电感 (µH)",
    "C_uF": "输出电容 (µF)",
    "Fsw_kHz": "开关频率 (kHz)",
    "R_load": "负载电阻 (Ω)",
    "Vin": "输入电压 (V)",
}
TARGET_LABELS = {
    "efficiency": "效率 (%)",
    "voltage_ripple_pct": "电压纹波 (%)",
    "line_regulation_pct": "电压调整率 (%)",
    "load_regulation_pct": "负载调整率 (%)",
}

VOUT_TARGET = 12.0


# ============================================================
# Per-topology plots
# ============================================================
def plot_dataset_distributions(df, topology, output_dir="figures"):
    """Plot distributions of features and targets."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

    if topology == "forward":
        feature_cols = FORWARD_FEATURE_COLS
    else:
        feature_cols = FLYBACK_FEATURE_COLS

    # Feature distributions
    n_feat = len(feature_cols)
    fig, axes = plt.subplots(1, n_feat, figsize=(4 * n_feat, 4))
    for i, col in enumerate(feature_cols):
        axes[i].hist(df[col], bins=40, alpha=0.7, color="steelblue", edgecolor="white")
        axes[i].set_xlabel(FEATURE_LABELS.get(col, col))
        axes[i].set_ylabel("频次")
        axes[i].set_title(f"{FEATURE_LABELS.get(col, col)}分布")
    fig.suptitle(f"{topo_cn} — 特征分布", fontsize=15, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"特征分布图_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()

    # Target distributions
    fig, axes = plt.subplots(1, 4, figsize=(18, 4))
    colors = ["#2ecc71", "#e74c3c", "#3498db", "#f39c12"]
    for i, col in enumerate(TARGET_COLS):
        axes[i].hist(df[col], bins=40, alpha=0.7, color=colors[i], edgecolor="white")
        axes[i].set_xlabel(TARGET_LABELS[col])
        axes[i].set_ylabel("频次")
        axes[i].set_title(f"{TARGET_LABELS[col]}分布")
    fig.suptitle(f"{topo_cn} — 目标分布", fontsize=15, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"目标分布图_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: 特征分布图_{topology}.png, 目标分布图_{topology}.png")


def plot_correlation_heatmap(df, topology, output_dir="figures"):
    """Correlation heatmap between features and targets."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

    if topology == "forward":
        feature_cols = FORWARD_FEATURE_COLS
    else:
        feature_cols = FLYBACK_FEATURE_COLS

    cols = feature_cols + TARGET_COLS
    labels = [FEATURE_LABELS.get(c, TARGET_LABELS.get(c, c)) for c in cols]

    corr = df[cols].corr()
    fig, ax = plt.subplots(figsize=(12, 10))
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r",
                center=0, vmin=-1, vmax=1, square=True,
                xticklabels=labels, yticklabels=labels, ax=ax)
    ax.set_title(f"{topo_cn} — 特征-目标相关性矩阵", fontsize=14, pad=15)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"相关性热力图_{topology}.png"), dpi=150)
    plt.close()
    print(f"  Saved: 相关性热力图_{topology}.png")


def plot_pareto_front(pareto_df, topology, output_dir="figures"):
    """Visualize Pareto front in 2D projections."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

    if pareto_df is None or len(pareto_df) == 0:
        print(f"  No Pareto data for {topology}.")
        return

    eff_col = "analytical_efficiency" if "analytical_efficiency" in pareto_df.columns else "pred_efficiency"
    rip_col = "analytical_ripple_pct" if "analytical_ripple_pct" in pareto_df.columns else "pred_ripple_pct"
    line_col = "analytical_line_reg_pct" if "analytical_line_reg_pct" in pareto_df.columns else "pred_line_reg_pct"
    load_col = "analytical_load_reg_pct" if "analytical_load_reg_pct" in pareto_df.columns else "pred_load_reg_pct"

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))

    ax = axes[0]
    sc = ax.scatter(pareto_df[eff_col], pareto_df[rip_col],
                    c=pareto_df["Fsw_kHz"], cmap="plasma", s=30, alpha=0.7,
                    edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("效率 (%)")
    ax.set_ylabel("电压纹波 (%)")
    ax.set_title("效率 vs 纹波")
    plt.colorbar(sc, ax=ax, label="开关频率 (kHz)")
    ax.grid(alpha=0.3)

    ax = axes[1]
    sc = ax.scatter(pareto_df[eff_col], pareto_df[line_col],
                    c=pareto_df["N"], cmap="viridis", s=30, alpha=0.7,
                    edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("效率 (%)")
    ax.set_ylabel("电压调整率 (%)")
    ax.set_title("效率 vs 电压调整率")
    plt.colorbar(sc, ax=ax, label="匝比 N")
    ax.grid(alpha=0.3)

    ax = axes[2]
    sc = ax.scatter(pareto_df[rip_col], pareto_df[load_col],
                    c=pareto_df["C_uF"], cmap="coolwarm", s=30, alpha=0.7,
                    edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("电压纹波 (%)")
    ax.set_ylabel("负载调整率 (%)")
    ax.set_title("纹波 vs 负载调整率")
    plt.colorbar(sc, ax=ax, label="电容 (µF)")
    ax.grid(alpha=0.3)

    fig.suptitle(f"{topo_cn} — Pareto前沿", fontsize=15, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"Pareto前沿_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: Pareto前沿_{topology}.png")


def plot_pareto_3d(pareto_df, topology, output_dir="figures"):
    """3D scatter of Pareto front."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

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
    ax.set_title(f"{topo_cn} — Pareto前沿三维视图", fontsize=14)
    plt.colorbar(sc, ax=ax, label="效率 (%)", shrink=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"Pareto前沿3D_{topology}.png"), dpi=150)
    plt.close()
    print(f"  Saved: Pareto前沿3D_{topology}.png")


def plot_loss_breakdown(topology, output_dir="figures"):
    """Pie chart of loss breakdown for baseline and optimized designs."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

    top_path = os.path.join("results", topology, "top_solutions.json")
    if not os.path.exists(top_path):
        print(f"  Not found: {top_path}")
        return

    with open(top_path, "r", encoding="utf-8") as f:
        top = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Baseline
    if topology == "forward":
        baseline = ForwardConverter(Vin=48, Vout_target=12, N=0.5,
                                    L=100e-6, C=100e-6, Fsw=100e3, R_load=5)
    else:
        baseline = FlybackConverter(Vin=48, Vout_target=12, N=0.5,
                                    Lm=200e-6, C=100e-6, Fsw=100e3, R_load=5)

    designs = [("基准设计", baseline)]

    # Optimized
    best_bal = top.get("best_balanced", {})
    if best_bal:
        if topology == "forward":
            opt = ForwardConverter(
                Vin=best_bal.get("Vin", 48), Vout_target=12, N=best_bal.get("N", 0.5),
                L=best_bal.get("L_uH", 100) * 1e-6, C=best_bal.get("C_uF", 100) * 1e-6,
                Fsw=best_bal.get("Fsw_kHz", 100) * 1e3, R_load=best_bal.get("R_load", 5),
            )
        else:
            opt = FlybackConverter(
                Vin=best_bal.get("Vin", 48), Vout_target=12, N=best_bal.get("N", 0.5),
                Lm=best_bal.get("Lm_uH", 200) * 1e-6, C=best_bal.get("C_uF", 100) * 1e-6,
                Fsw=best_bal.get("Fsw_kHz", 100) * 1e3, R_load=best_bal.get("R_load", 5),
            )
        designs.append(("优化方案（平衡型）", opt))

    colors = ["#e74c3c", "#f39c12", "#9b59b6", "#2ecc71", "#3498db", "#1abc9c", "#e67e22", "#95a5a6"]

    for i, (title, conv) in enumerate(designs):
        if i >= 2:
            break
        breakdown = conv.loss_breakdown()
        labels = list(breakdown.keys())
        values = list(breakdown.values())
        total = sum(values)

        ax = axes[i]
        wedges, texts, autotexts = ax.pie(
            values, labels=None,
            autopct=lambda pct: f"{pct:.1f}%\n({pct*total/100:.3f}W)",
            colors=colors[:len(values)], startangle=90, pctdistance=0.75,
            textprops={"fontsize": 8}
        )
        ax.legend(labels, loc="lower center", bbox_to_anchor=(0.5, -0.15),
                  ncol=2, fontsize=9)
        ax.set_title(f"{title}\n总损耗: {total:.3f}W, η={conv.efficiency():.1f}%",
                     fontsize=12, pad=10)

    fig.suptitle(f"{topo_cn} — 损耗分解对比", fontsize=15, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"损耗分解对比_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: 损耗分解对比_{topology}.png")


def plot_optimization_comparison(topology, output_dir="figures"):
    """Compare baseline vs optimized solutions."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

    top_path = os.path.join("results", topology, "top_solutions.json")
    if not os.path.exists(top_path):
        print(f"  Not found: {top_path}")
        return

    with open(top_path, "r", encoding="utf-8") as f:
        top = json.load(f)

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
    ax.bar(x - width, baseline_vals, width, label="基准设计", color="#95a5a6", alpha=0.85)
    ax.bar(x, best_eff_vals, width, label="最优效率方案", color="#2ecc71", alpha=0.85)
    ax.bar(x + width, best_bal_vals, width, label="最优平衡方案", color="#3498db", alpha=0.85)

    ax.set_ylabel("数值", fontsize=12)
    ax.set_title(f"{topo_cn} — 优化前后对比", fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=11)
    ax.legend(fontsize=11)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"优化前后对比_{topology}.png"), dpi=150)
    plt.close()
    print(f"  Saved: 优化前后对比_{topology}.png")


# ============================================================
# Cross-topology comparison plots
# ============================================================
def plot_topology_comparison(df_fwd, df_flb, output_dir="figures"):
    """Compare forward vs flyback performance distributions."""
    os.makedirs(output_dir, exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.flatten()

    for i, (col, label) in enumerate(zip(TARGET_COLS, TARGET_LABELS.values())):
        ax = axes[i]
        ax.hist(df_fwd[col], bins=40, alpha=0.6, color="#3498db", label="正激", edgecolor="white")
        ax.hist(df_flb[col], bins=40, alpha=0.6, color="#e74c3c", label="反激", edgecolor="white")
        ax.set_xlabel(label, fontsize=11)
        ax.set_ylabel("频次", fontsize=11)
        ax.set_title(f"{label} — 拓扑对比", fontsize=12)
        ax.legend(fontsize=10)
        ax.grid(alpha=0.2)

    fig.suptitle("正激 vs 反激变换器 — 性能分布对比", fontsize=15, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "拓扑性能对比.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  Saved: 拓扑性能对比.png")


def plot_topology_pareto_overlay(output_dir="figures"):
    """Overlay Pareto fronts of both topologies."""
    os.makedirs(output_dir, exist_ok=True)

    fwd_path = "results/forward/pareto_front.csv"
    flb_path = "results/flyback/pareto_front.csv"

    if not os.path.exists(fwd_path) or not os.path.exists(flb_path):
        print("  Pareto data not found for overlay plot.")
        return

    df_fwd = pd.read_csv(fwd_path)
    df_flb = pd.read_csv(flb_path)

    eff_col = "analytical_efficiency" if "analytical_efficiency" in df_fwd.columns else "pred_efficiency"
    rip_col = "analytical_ripple_pct" if "analytical_ripple_pct" in df_fwd.columns else "pred_ripple_pct"

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Efficiency vs Ripple
    ax = axes[0]
    ax.scatter(df_fwd[eff_col], df_fwd[rip_col], s=25, alpha=0.6,
               color="#3498db", label="正激", edgecolors="gray", linewidths=0.3)
    ax.scatter(df_flb[eff_col], df_flb[rip_col], s=25, alpha=0.6,
               color="#e74c3c", label="反激", edgecolors="gray", linewidths=0.3)
    ax.set_xlabel("效率 (%)", fontsize=12)
    ax.set_ylabel("电压纹波 (%)", fontsize=12)
    ax.set_title("Pareto前沿对比：效率 vs 纹波", fontsize=13)
    ax.legend(fontsize=11)
    ax.grid(alpha=0.3)

    # Efficiency box comparison
    ax = axes[1]
    data_for_box = [
        df_fwd[eff_col].dropna().values,
        df_flb[eff_col].dropna().values,
    ]
    bp = ax.boxplot(data_for_box, labels=["正激", "反激"], patch_artist=True,
                    boxprops=dict(alpha=0.7))
    bp["boxes"][0].set_facecolor("#3498db")
    bp["boxes"][1].set_facecolor("#e74c3c")
    ax.set_ylabel("效率 (%)", fontsize=12)
    ax.set_title("Pareto解集效率分布", fontsize=13)
    ax.grid(alpha=0.3)

    fig.suptitle("正激 vs 反激 — Pareto前沿对比", fontsize=15, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Pareto前沿拓扑对比.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  Saved: Pareto前沿拓扑对比.png")


def plot_topology_loss_comparison(output_dir="figures"):
    """Side-by-side loss breakdown for forward vs flyback baseline."""
    os.makedirs(output_dir, exist_ok=True)

    fwd = ForwardConverter(Vin=48, Vout_target=12, N=0.5,
                           L=100e-6, C=100e-6, Fsw=100e3, R_load=5)
    flb = FlybackConverter(Vin=48, Vout_target=12, N=0.5,
                           Lm=200e-6, C=100e-6, Fsw=100e3, R_load=5)

    fwd_bd = fwd.loss_breakdown()
    flb_bd = flb.loss_breakdown()

    # Unify keys (forward has 电感铜损, flyback doesn't)
    all_keys = list(dict.fromkeys(list(fwd_bd.keys()) + list(flb_bd.keys())))

    fwd_vals = [fwd_bd.get(k, 0) for k in all_keys]
    flb_vals = [flb_bd.get(k, 0) for k in all_keys]

    x = np.arange(len(all_keys))
    width = 0.35

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.barh(x - width/2, fwd_vals, width, label=f"正激 (η={fwd.efficiency():.1f}%)",
            color="#3498db", alpha=0.85)
    ax.barh(x + width/2, flb_vals, width, label=f"反激 (η={flb.efficiency():.1f}%)",
            color="#e74c3c", alpha=0.85)

    ax.set_yticks(x)
    ax.set_yticklabels(all_keys, fontsize=11)
    ax.set_xlabel("损耗 (W)", fontsize=12)
    ax.set_title("正激 vs 反激 — 基准设计损耗分解对比", fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "拓扑损耗对比.png"), dpi=150)
    plt.close()
    print("  Saved: 拓扑损耗对比.png")


def plot_parameter_sensitivity(df, topology, output_dir="figures"):
    """Scatter plots showing parameter effects on targets."""
    os.makedirs(output_dir, exist_ok=True)
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"

    if topology == "forward":
        feature_cols = FORWARD_FEATURE_COLS
    else:
        feature_cols = FLYBACK_FEATURE_COLS

    n_feat = len(feature_cols)
    fig, axes = plt.subplots(4, n_feat, figsize=(4 * n_feat, 16))

    for i, target in enumerate(TARGET_COLS):
        for j, feature in enumerate(feature_cols):
            ax = axes[i][j]
            scatter = ax.scatter(df[feature], df[target], alpha=0.15, s=8,
                                 c=df["efficiency"], cmap="viridis", edgecolors="none")
            ax.set_xlabel(FEATURE_LABELS.get(feature, feature), fontsize=9)
            ax.set_ylabel(TARGET_LABELS[target], fontsize=9)
            ax.grid(alpha=0.2)
            if i == 0:
                ax.set_title(FEATURE_LABELS.get(feature, feature), fontsize=11, fontweight="bold")

    fig.suptitle(f"{topo_cn} — 参数灵敏度分析", fontsize=16, y=1.01)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, f"参数灵敏度_{topology}.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved: 参数灵敏度_{topology}.png")


# ============================================================
# Main
# ============================================================
def generate_all_figures(output_dir="figures"):
    """Generate all visualization figures."""
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n{'='*65}")
    print("Generating All Figures")
    print(f"{'='*65}")

    # Load datasets
    df_fwd = pd.read_csv("data/forward_clean.csv")
    df_flb = pd.read_csv("data/flyback_clean.csv")
    print(f"  Forward dataset: {len(df_fwd)} samples")
    print(f"  Flyback dataset: {len(df_flb)} samples")

    # Per-topology plots
    for topo, df in [("forward", df_fwd), ("flyback", df_flb)]:
        print(f"\n--- {topo} ---")
        plot_dataset_distributions(df, topo, output_dir)
        plot_correlation_heatmap(df, topo, output_dir)
        plot_parameter_sensitivity(df, topo, output_dir)

        pareto_path = f"results/{topo}/pareto_front.csv"
        if os.path.exists(pareto_path):
            pareto_df = pd.read_csv(pareto_path)
            plot_pareto_front(pareto_df, topo, output_dir)
            plot_pareto_3d(pareto_df, topo, output_dir)

        plot_optimization_comparison(topo, output_dir)
        plot_loss_breakdown(topo, output_dir)

    # Cross-topology comparison
    print(f"\n--- 拓扑对比 ---")
    plot_topology_comparison(df_fwd, df_flb, output_dir)
    plot_topology_pareto_overlay(output_dir)
    plot_topology_loss_comparison(output_dir)

    print(f"\nAll figures saved to: {output_dir}/")


if __name__ == "__main__":
    generate_all_figures()
