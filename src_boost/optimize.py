"""
Multi-Objective Optimization using NSGA-II

Optimizes Boost converter parameters (L, C, Fsw) to simultaneously:
    - Maximize efficiency
    - Minimize voltage ripple
    - Minimize line regulation
    - Minimize load regulation

Uses the trained ML surrogate model for fast fitness evaluation,
then validates Pareto-optimal solutions with the analytical model.
"""

import os
import json
import numpy as np
import pandas as pd
import joblib
from deap import base, creator, tools, algorithms
# 核心修改1：替换为Boost变换器模型
from src_boost.circuit_model import BoostConverter

# ============================================================
# Configuration
# ============================================================
FEATURE_COLS = ["L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]

# 核心修改2：Boost变换器的参数边界（适配Boost拓扑特性）
PARAM_BOUNDS = {
    "L_uH":    (5.0, 300.0),    # Boost电感通常比Buck更小
    "C_uF":    (20.0, 300.0),   # Boost电容通常更大（输出纹波要求）
    "Fsw_kHz": (20.0, 500.0),   # Boost开关频率可更高
    "R_load":  (10.0, 100.0),   # Boost负载电阻范围适配输出电压提升
    "Vin":     (12.0, 48.0),    # Boost输入电压（典型12-48V，输出更高）
}

# NSGA-II参数（无需核心修改，保持通用）
POP_SIZE = 200
N_GEN = 100
CXPB = 0.8     # 交叉概率
MUTPB = 0.2    # 变异概率
ETA_CX = 20    # 交叉分布指数
ETA_MUT = 20   # 变异分布指数

RANDOM_SEED = 42


def load_surrogate_model(model_path="results/best_boost_model.pkl", scaler_path="results/boost_scaler.pkl"):
    """Load trained surrogate model and scaler (Boost版本模型)"""
    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    print(f"Loaded Boost surrogate model from {model_path}")
    return model, scaler


def setup_nsga2():
    """Configure DEAP NSGA-II framework (逻辑通用，无需修改)"""
    # 4个目标：最大化效率，最小化纹波、线性调整率、负载调整率
    # DEAP默认最小化，因此效率取正权重
    if not hasattr(creator, "FitnessMulti"):
        creator.create("FitnessMulti", base.Fitness, weights=(1.0, -1.0, -1.0, -1.0))
    if not hasattr(creator, "Individual"):
        creator.create("Individual", list, fitness=creator.FitnessMulti)

    toolbox = base.Toolbox()

    # 参数边界转为列表
    bounds_low = [PARAM_BOUNDS[k][0] for k in FEATURE_COLS]
    bounds_high = [PARAM_BOUNDS[k][1] for k in FEATURE_COLS]

    # 个体生成器
    def create_individual():
        ind = [np.random.uniform(lo, hi) for lo, hi in zip(bounds_low, bounds_high)]
        return creator.Individual(ind)

    toolbox.register("individual", create_individual)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)

    # 遗传算子（带边界约束）
    toolbox.register("mate", tools.cxSimulatedBinaryBounded,
                     low=bounds_low, up=bounds_high, eta=ETA_CX)
    toolbox.register("mutate", tools.mutPolynomialBounded,
                     low=bounds_low, up=bounds_high, eta=ETA_MUT, indpb=1.0/len(FEATURE_COLS))
    toolbox.register("select", tools.selNSGA2)

    return toolbox, bounds_low, bounds_high


def evaluate_surrogate(individual, model, scaler):
    """
    Fitness function using surrogate model (适配Boost物理约束)

    Returns
    -------
    tuple : (efficiency, ripple_pct, line_reg_pct, load_reg_pct)
    """
    X = np.array(individual).reshape(1, -1)
    X_scaled = scaler.transform(X)
    y_pred = model.predict(X_scaled)[0]

    efficiency = y_pred[0]
    ripple = y_pred[1]
    line_reg = y_pred[2]
    load_reg = y_pred[3]

    # 核心修改3：Boost的物理约束校验
    # Boost效率范围（0-100%），无效值惩罚
    if efficiency < 0 or efficiency > 100:
        efficiency = 0.0
    # Boost电压纹波不可能为负，负值惩罚为大值
    if ripple < 0:
        ripple = 100.0
    # Boost输出电压高于输入，纹波百分比通常更小，额外约束
    if ripple > 20:  # Boost纹波一般<20%，超范围惩罚
        ripple = 100.0

    return (efficiency, ripple, line_reg, load_reg)


def run_optimization(model, scaler, output_dir="results"):
    """
    Run NSGA-II multi-objective optimization (逻辑通用，无需修改)

    Returns
    -------
    pd.DataFrame : Pareto-optimal solutions
    """
    os.makedirs(output_dir, exist_ok=True)
    np.random.seed(RANDOM_SEED)

    toolbox, bounds_low, bounds_high = setup_nsga2()
    toolbox.register("evaluate", evaluate_surrogate, model=model, scaler=scaler)

    # 初始化种群
    pop = toolbox.population(n=POP_SIZE)

    # 评估初始种群
    fitnesses = [toolbox.evaluate(ind) for ind in pop]
    for ind, fit in zip(pop, fitnesses):
        ind.fitness.values = fit

    # 初始化拥挤度
    pop = toolbox.select(pop, len(pop))

    # 统计信息
    stats = tools.Statistics(lambda ind: ind.fitness.values)
    stats.register("avg", lambda x: np.mean(x, axis=0))
    stats.register("min", lambda x: np.min(x, axis=0))
    stats.register("max", lambda x: np.max(x, axis=0))

    # 帕累托前沿保存
    hof = tools.ParetoFront()

    print(f"\n{'='*60}")
    print(f"NSGA-II Optimization (Boost): {POP_SIZE} pop × {N_GEN} gen")
    print(f"{'='*60}")

    # 运行NSGA-II
    logbook = tools.Logbook()
    logbook.header = ["gen", "nevals"]

    for gen in range(N_GEN):
        # 选择并克隆子代
        offspring = tools.selTournamentDCD(pop, len(pop))
        offspring = [toolbox.clone(ind) for ind in offspring]

        # 交叉操作
        for i in range(0, len(offspring) - 1, 2):
            if np.random.random() < CXPB:
                toolbox.mate(offspring[i], offspring[i+1])
                del offspring[i].fitness.values
                del offspring[i+1].fitness.values

        # 变异操作
        for ind in offspring:
            if np.random.random() < MUTPB:
                toolbox.mutate(ind)
                del ind.fitness.values

        # 评估无效个体
        invalid_ind = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = [toolbox.evaluate(ind) for ind in invalid_ind]
        for ind, fit in zip(invalid_ind, fitnesses):
            ind.fitness.values = fit

        # 选择下一代种群
        pop = toolbox.select(pop + offspring, POP_SIZE)
        hof.update(pop)

        if (gen + 1) % 20 == 0:
            record = stats.compile(pop)
            avg_eff = record["avg"][0]
            avg_rip = record["avg"][1]
            print(f"  Gen {gen+1:3d}: avg_eff={avg_eff:.2f}%, avg_ripple={avg_rip:.4f}%, "
                  f"pareto_size={len(hof)}")

    print(f"\nOptimization complete. Pareto front size: {len(hof)}")

    # 提取帕累托前沿
    pareto_solutions = extract_pareto_front(hof, model, scaler)

    # 用Boost解析模型验证
    pareto_validated = validate_with_analytical(pareto_solutions)

    # 保存结果
    pareto_validated.to_csv(os.path.join(output_dir, "boost_pareto_front.csv"), index=False)
    print(f"Saved: boost_pareto_front.csv ({len(pareto_validated)} solutions)")

    # 展示最优解
    display_top_solutions(pareto_validated, output_dir)

    return pareto_validated


def extract_pareto_front(hof, model, scaler):
    """Convert Pareto front individuals to DataFrame (逻辑通用)"""
    data = []
    for ind in hof:
        row = {name: val for name, val in zip(FEATURE_COLS, ind)}
        row["pred_efficiency"] = ind.fitness.values[0]
        row["pred_ripple_pct"] = ind.fitness.values[1]
        row["pred_line_reg_pct"] = ind.fitness.values[2]
        row["pred_load_reg_pct"] = ind.fitness.values[3]
        data.append(row)
    return pd.DataFrame(data)


def validate_with_analytical(df_pareto):
    """Validate surrogate predictions with Boost analytical model"""
    print("\nValidating Boost Pareto solutions with analytical model...")

    validated = []
    for _, row in df_pareto.iterrows():
        # 核心修改4：初始化Boost变换器（输出电压目标适配Boost）
        # Boost典型输出：输入12-48V → 输出48V（示例），可根据需求调整
        conv = BoostConverter(
            Vin=row["Vin"],
            Vout_target=48.0,  # Boost输出电压（高于输入）
            L=row["L_uH"] * 1e-6,
            C=row["C_uF"] * 1e-6,
            Fsw=row["Fsw_kHz"] * 1e3,
            R_load=row["R_load"],
        )
        result = conv.evaluate()

        validated_row = dict(row)
        validated_row["analytical_efficiency"] = result["efficiency"]
        validated_row["analytical_ripple_pct"] = result["voltage_ripple_pct"]
        validated_row["analytical_line_reg_pct"] = result["line_regulation_pct"]
        validated_row["analytical_load_reg_pct"] = result["load_regulation_pct"]

        # 预测误差
        validated_row["eff_error"] = abs(row["pred_efficiency"] - result["efficiency"])
        validated_row["ripple_error"] = abs(row["pred_ripple_pct"] - result["voltage_ripple_pct"])

        validated.append(validated_row)

    df = pd.DataFrame(validated)

    avg_eff_err = df["eff_error"].mean()
    avg_rip_err = df["ripple_error"].mean()
    print(f"  Avg efficiency prediction error: {avg_eff_err:.4f}%")
    print(f"  Avg ripple prediction error:     {avg_rip_err:.4f}%")

    return df


def display_top_solutions(df, output_dir):
    """Display and save top Boost solutions for different priorities"""
    print(f"\n{'='*60}")
    print("Top Optimized Boost Solutions")
    print(f"{'='*60}")

    top_solutions = {}

    # 最高效率
    idx = df["analytical_efficiency"].idxmax()
    row = df.loc[idx]
    print(f"\n[Best Efficiency]")
    print(f"  L={row['L_uH']:.1f}µH, C={row['C_uF']:.1f}µF, "
          f"Fsw={row['Fsw_kHz']:.1f}kHz, R={row['R_load']:.1f}Ω, Vin={row['Vin']:.1f}V")
    print(f"  η={row['analytical_efficiency']:.2f}%, "
          f"ripple={row['analytical_ripple_pct']:.4f}%, "
          f"line_reg={row['analytical_line_reg_pct']:.4f}%, "
          f"load_reg={row['analytical_load_reg_pct']:.4f}%")
    top_solutions["best_efficiency"] = row.to_dict()

    # 最低纹波
    idx = df["analytical_ripple_pct"].idxmin()
    row = df.loc[idx]
    print(f"\n[Lowest Ripple]")
    print(f"  L={row['L_uH']:.1f}µH, C={row['C_uF']:.1f}µF, "
          f"Fsw={row['Fsw_kHz']:.1f}kHz, R={row['R_load']:.1f}Ω, Vin={row['Vin']:.1f}V")
    print(f"  η={row['analytical_efficiency']:.2f}%, "
          f"ripple={row['analytical_ripple_pct']:.4f}%, "
          f"line_reg={row['analytical_line_reg_pct']:.4f}%, "
          f"load_reg={row['analytical_load_reg_pct']:.4f}%")
    top_solutions["lowest_ripple"] = row.to_dict()

    # 最优平衡（加权得分）
    df_temp = df.copy()
    # 归一化目标到[0,1]
    for col, direction in [("analytical_efficiency", "max"),
                           ("analytical_ripple_pct", "min"),
                           ("analytical_line_reg_pct", "min"),
                           ("analytical_load_reg_pct", "min")]:
        col_min, col_max = df_temp[col].min(), df_temp[col].max()
        if col_max - col_min > 0:
            if direction == "max":
                df_temp[f"{col}_norm"] = (df_temp[col] - col_min) / (col_max - col_min)
            else:
                df_temp[f"{col}_norm"] = 1 - (df_temp[col] - col_min) / (col_max - col_min)
        else:
            df_temp[f"{col}_norm"] = 1.0

    df_temp["balanced_score"] = (
        0.4 * df_temp["analytical_efficiency_norm"] +
        0.3 * df_temp["analytical_ripple_pct_norm"] +
        0.15 * df_temp["analytical_line_reg_pct_norm"] +
        0.15 * df_temp["analytical_load_reg_pct_norm"]
    )
    idx = df_temp["balanced_score"].idxmax()
    row = df.loc[idx]
    print(f"\n[Best Balanced (40% eff + 30% ripple + 15% line + 15% load)]")
    print(f"  L={row['L_uH']:.1f}µH, C={row['C_uF']:.1f}µF, "
          f"Fsw={row['Fsw_kHz']:.1f}kHz, R={row['R_load']:.1f}Ω, Vin={row['Vin']:.1f}V")
    print(f"  η={row['analytical_efficiency']:.2f}%, "
          f"ripple={row['analytical_ripple_pct']:.4f}%, "
          f"line_reg={row['analytical_line_reg_pct']:.4f}%, "
          f"load_reg={row['analytical_load_reg_pct']:.4f}%")
    top_solutions["best_balanced"] = row.to_dict()

    # 核心修改5：Boost基线设计（替换为经典Boost参数）
    print(f"\n[Baseline Boost Design (from schematic)]")
    baseline = BoostConverter(Vin=24, Vout_target=48, L=100e-6, C=100e-6, Fsw=50e3, R_load=20)
    br = baseline.evaluate()
    print(f"  L=100µH, C=100µF, Fsw=50kHz, R=20Ω, Vin=24V")
    print(f"  η={br['efficiency']:.2f}%, "
          f"ripple={br['voltage_ripple_pct']:.4f}%, "
          f"line_reg={br['line_regulation_pct']:.4f}%, "
          f"load_reg={br['load_regulation_pct']:.4f}%")
    top_solutions["baseline"] = br

    # 保存最优解
    with open(os.path.join(output_dir, "boost_top_solutions.json"), "w") as f:
        json.dump({k: {kk: float(vv) if isinstance(vv, (np.floating, float)) else vv
                       for kk, vv in v.items()}
                   for k, v in top_solutions.items()}, f, indent=2, default=str)
    print(f"\nSaved: boost_top_solutions.json")


if __name__ == "__main__":
    # 加载Boost专用的代理模型
    model, scaler = load_surrogate_model()
    pareto_df = run_optimization(model, scaler, output_dir="results")
    print(f"\nBoost Pareto front: {len(pareto_df)} solutions")