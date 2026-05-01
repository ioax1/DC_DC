"""
Multi-Objective Optimization using NSGA-II

Optimizes forward/flyback converter parameters to simultaneously:
    - Maximize efficiency
    - Minimize voltage ripple
    - Minimize line regulation
    - Minimize load regulation

Uses trained ML surrogate models for fast fitness evaluation,
then validates Pareto-optimal solutions with analytical models.
"""

import os
import json
import numpy as np
import pandas as pd
import joblib
from deap import base, creator, tools, algorithms
from src_flyback_forward.circuit_model import ForwardConverter, FlybackConverter


# ============================================================
# Configuration
# ============================================================
FORWARD_FEATURE_COLS = ["N", "L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
FLYBACK_FEATURE_COLS = ["N", "Lm_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]

# Parameter bounds
FORWARD_BOUNDS = {
    "N":       (0.2, 1.5),
    "L_uH":   (20.0, 500.0),
    "C_uF":   (22.0, 470.0),
    "Fsw_kHz": (50.0, 300.0),
    "R_load":  (2.0, 30.0),
    "Vin":     (24.0, 72.0),
}

FLYBACK_BOUNDS = {
    "N":       (0.2, 1.5),
    "Lm_uH":  (50.0, 1000.0),
    "C_uF":   (22.0, 470.0),
    "Fsw_kHz": (50.0, 300.0),
    "R_load":  (2.0, 30.0),
    "Vin":     (24.0, 72.0),
}

# NSGA-II parameters
POP_SIZE = 200
N_GEN = 100
CXPB = 0.8
MUTPB = 0.2
ETA_CX = 20
ETA_MUT = 20
RANDOM_SEED = 42
VOUT_TARGET = 12.0


def load_surrogate_model(topology="forward", model_dir="results"):
    """Load trained surrogate model and scaler."""
    topo_dir = os.path.join(model_dir, topology)
    model = joblib.load(os.path.join(topo_dir, "best_model.pkl"))
    scaler = joblib.load(os.path.join(topo_dir, "scaler.pkl"))
    print(f"Loaded [{topology}] surrogate model from {topo_dir}")
    return model, scaler


def setup_nsga2(param_bounds, feature_cols):
    """Configure DEAP NSGA-II framework."""
    # 4 objectives: maximize efficiency, minimize ripple/line_reg/load_reg
    if not hasattr(creator, "FitnessMulti"):
        creator.create("FitnessMulti", base.Fitness, weights=(1.0, -1.0, -1.0, -1.0))
    if not hasattr(creator, "Individual"):
        creator.create("Individual", list, fitness=creator.FitnessMulti)

    toolbox = base.Toolbox()

    bounds_low = [param_bounds[k][0] for k in feature_cols]
    bounds_high = [param_bounds[k][1] for k in feature_cols]

    def create_individual():
        ind = [np.random.uniform(lo, hi) for lo, hi in zip(bounds_low, bounds_high)]
        return creator.Individual(ind)

    toolbox.register("individual", create_individual)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)

    toolbox.register("mate", tools.cxSimulatedBinaryBounded,
                     low=bounds_low, up=bounds_high, eta=ETA_CX)
    toolbox.register("mutate", tools.mutPolynomialBounded,
                     low=bounds_low, up=bounds_high, eta=ETA_MUT,
                     indpb=1.0/len(feature_cols))
    toolbox.register("select", tools.selNSGA2)

    return toolbox, bounds_low, bounds_high


def evaluate_surrogate(individual, model, scaler):
    """Fitness function using surrogate model."""
    X = np.array(individual).reshape(1, -1)
    X_scaled = scaler.transform(X)
    y_pred = model.predict(X_scaled)[0]

    efficiency = y_pred[0]
    ripple = y_pred[1]
    line_reg = y_pred[2]
    load_reg = y_pred[3]

    if efficiency < 0 or efficiency > 100:
        efficiency = 0.0
    if ripple < 0:
        ripple = 100.0

    return (efficiency, ripple, line_reg, load_reg)


def run_optimization(model, scaler, topology="forward", output_dir="results"):
    """
    Run NSGA-II multi-objective optimization for one topology.

    Returns
    -------
    pd.DataFrame : Pareto-optimal solutions
    """
    topo_dir = os.path.join(output_dir, topology)
    os.makedirs(topo_dir, exist_ok=True)
    np.random.seed(RANDOM_SEED)

    if topology == "forward":
        feature_cols = FORWARD_FEATURE_COLS
        param_bounds = FORWARD_BOUNDS
    else:
        feature_cols = FLYBACK_FEATURE_COLS
        param_bounds = FLYBACK_BOUNDS

    toolbox, bounds_low, bounds_high = setup_nsga2(param_bounds, feature_cols)
    toolbox.register("evaluate", evaluate_surrogate, model=model, scaler=scaler)

    # Initialize population
    pop = toolbox.population(n=POP_SIZE)

    # Evaluate initial population
    fitnesses = [toolbox.evaluate(ind) for ind in pop]
    for ind, fit in zip(pop, fitnesses):
        ind.fitness.values = fit

    pop = toolbox.select(pop, len(pop))

    # Statistics
    stats = tools.Statistics(lambda ind: ind.fitness.values)
    stats.register("avg", lambda x: np.mean(x, axis=0))

    # Hall of fame (Pareto front)
    hof = tools.ParetoFront()

    topo_cn = "正激" if topology == "forward" else "反激"
    print(f"\n{'='*65}")
    print(f"[{topo_cn}] NSGA-II Optimization: {POP_SIZE} pop × {N_GEN} gen")
    print(f"{'='*65}")

    for gen in range(N_GEN):
        offspring = tools.selTournamentDCD(pop, len(pop))
        offspring = [toolbox.clone(ind) for ind in offspring]

        for i in range(0, len(offspring) - 1, 2):
            if np.random.random() < CXPB:
                toolbox.mate(offspring[i], offspring[i+1])
                del offspring[i].fitness.values
                del offspring[i+1].fitness.values

        for ind in offspring:
            if np.random.random() < MUTPB:
                toolbox.mutate(ind)
                del ind.fitness.values

        invalid_ind = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = [toolbox.evaluate(ind) for ind in invalid_ind]
        for ind, fit in zip(invalid_ind, fitnesses):
            ind.fitness.values = fit

        pop = toolbox.select(pop + offspring, POP_SIZE)
        hof.update(pop)

        if (gen + 1) % 20 == 0:
            record = stats.compile(pop)
            avg_eff = record["avg"][0]
            avg_rip = record["avg"][1]
            print(f"  Gen {gen+1:3d}: avg_eff={avg_eff:.2f}%, avg_ripple={avg_rip:.4f}%, "
                  f"pareto_size={len(hof)}")

    print(f"  Optimization complete. Pareto front size: {len(hof)}")

    # Extract Pareto front
    pareto_df = extract_pareto_front(hof, feature_cols, topology)

    # Validate with analytical model
    pareto_validated = validate_with_analytical(pareto_df, topology)

    # Save
    pareto_validated.to_csv(os.path.join(topo_dir, "pareto_front.csv"), index=False)
    print(f"  Saved: pareto_front.csv ({len(pareto_validated)} solutions)")

    # Display top solutions
    display_top_solutions(pareto_validated, topology, topo_dir)

    return pareto_validated


def extract_pareto_front(hof, feature_cols, topology):
    """Convert Pareto front individuals to DataFrame."""
    data = []
    for ind in hof:
        row = {name: val for name, val in zip(feature_cols, ind)}
        row["topology"] = topology
        row["pred_efficiency"] = ind.fitness.values[0]
        row["pred_ripple_pct"] = ind.fitness.values[1]
        row["pred_line_reg_pct"] = ind.fitness.values[2]
        row["pred_load_reg_pct"] = ind.fitness.values[3]
        data.append(row)
    return pd.DataFrame(data)


def validate_with_analytical(df_pareto, topology):
    """Validate surrogate predictions with analytical model."""
    topo_cn = "正激" if topology == "forward" else "反激"
    print(f"\n  [{topo_cn}] Validating Pareto solutions with analytical model...")

    validated = []
    for _, row in df_pareto.iterrows():
        try:
            if topology == "forward":
                conv = ForwardConverter(
                    Vin=row["Vin"], Vout_target=VOUT_TARGET, N=row["N"],
                    L=row["L_uH"] * 1e-6, C=row["C_uF"] * 1e-6,
                    Fsw=row["Fsw_kHz"] * 1e3, R_load=row["R_load"],
                )
            else:
                conv = FlybackConverter(
                    Vin=row["Vin"], Vout_target=VOUT_TARGET, N=row["N"],
                    Lm=row["Lm_uH"] * 1e-6, C=row["C_uF"] * 1e-6,
                    Fsw=row["Fsw_kHz"] * 1e3, R_load=row["R_load"],
                )
            result = conv.evaluate()

            validated_row = dict(row)
            validated_row["analytical_efficiency"] = result["efficiency"]
            validated_row["analytical_ripple_pct"] = result["voltage_ripple_pct"]
            validated_row["analytical_line_reg_pct"] = result["line_regulation_pct"]
            validated_row["analytical_load_reg_pct"] = result["load_regulation_pct"]
            validated_row["eff_error"] = abs(row["pred_efficiency"] - result["efficiency"])
            validated_row["ripple_error"] = abs(row["pred_ripple_pct"] - result["voltage_ripple_pct"])
            validated.append(validated_row)
        except Exception:
            pass

    df = pd.DataFrame(validated)
    if len(df) > 0:
        print(f"  Avg efficiency error: {df['eff_error'].mean():.4f}%")
        print(f"  Avg ripple error:     {df['ripple_error'].mean():.4f}%")
    return df


def display_top_solutions(df, topology, output_dir):
    """Display and save top solutions."""
    topo_cn = "正激变换器" if topology == "forward" else "反激变换器"
    print(f"\n{'='*65}")
    print(f"[{topo_cn}] Top Optimized Solutions")
    print(f"{'='*65}")

    if len(df) == 0:
        print("  No valid solutions found.")
        return

    top_solutions = {}

    # Best efficiency
    idx = df["analytical_efficiency"].idxmax()
    row = df.loc[idx]
    print(f"\n  [最高效率]")
    _print_solution(row, topology)
    top_solutions["best_efficiency"] = row.to_dict()

    # Lowest ripple
    idx = df["analytical_ripple_pct"].idxmin()
    row = df.loc[idx]
    print(f"\n  [最低纹波]")
    _print_solution(row, topology)
    top_solutions["lowest_ripple"] = row.to_dict()

    # Best balanced
    df_temp = df.copy()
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
    print(f"\n  [最优平衡方案]")
    _print_solution(row, topology)
    top_solutions["best_balanced"] = row.to_dict()

    # Baseline design
    print(f"\n  [基准设计]")
    if topology == "forward":
        baseline = ForwardConverter(Vin=48, Vout_target=12, N=0.5,
                                    L=100e-6, C=100e-6, Fsw=100e3, R_load=5)
    else:
        baseline = FlybackConverter(Vin=48, Vout_target=12, N=0.5,
                                    Lm=200e-6, C=100e-6, Fsw=100e3, R_load=5)
    br = baseline.evaluate()
    print(f"    η={br['efficiency']:.2f}%, ripple={br['voltage_ripple_pct']:.4f}%, "
          f"line_reg={br['line_regulation_pct']:.4f}%, load_reg={br['load_regulation_pct']:.4f}%")
    top_solutions["baseline"] = br

    # Save
    with open(os.path.join(output_dir, "top_solutions.json"), "w") as f:
        json.dump({k: {kk: float(vv) if isinstance(vv, (np.floating, float)) else vv
                       for kk, vv in v.items()}
                   for k, v in top_solutions.items()}, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n  Saved: top_solutions.json")


def _print_solution(row, topology):
    """Helper to print a solution row."""
    if topology == "forward":
        print(f"    N={row['N']:.2f}, L={row['L_uH']:.1f}µH, C={row['C_uF']:.1f}µF, "
              f"Fsw={row['Fsw_kHz']:.1f}kHz, R={row['R_load']:.1f}Ω, Vin={row['Vin']:.1f}V")
    else:
        print(f"    N={row['N']:.2f}, Lm={row['Lm_uH']:.1f}µH, C={row['C_uF']:.1f}µF, "
              f"Fsw={row['Fsw_kHz']:.1f}kHz, R={row['R_load']:.1f}Ω, Vin={row['Vin']:.1f}V")
    print(f"    η={row['analytical_efficiency']:.2f}%, ripple={row['analytical_ripple_pct']:.4f}%, "
          f"line_reg={row['analytical_line_reg_pct']:.4f}%, load_reg={row['analytical_load_reg_pct']:.4f}%")


def optimize_both_topologies(output_dir="results"):
    """Run optimization for both forward and flyback converters."""
    results = {}

    for topo in ["forward", "flyback"]:
        model, scaler = load_surrogate_model(topo, output_dir)
        pareto_df = run_optimization(model, scaler, topo, output_dir)
        results[topo] = pareto_df

    return results


if __name__ == "__main__":
    results = optimize_both_topologies(output_dir="results")
    for topo, df in results.items():
        print(f"\n[{topo}] Pareto front: {len(df)} solutions")
