"""
Multi-Objective Optimization using NSGA-II

Optimizes Buck converter parameters (L, C, Fsw) to simultaneously:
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
from src.circuit_model import BuckConverter

# ============================================================
# Configuration
# ============================================================
FEATURE_COLS = ["L_uH", "C_uF", "Fsw_kHz", "R_load", "Vin"]
TARGET_COLS = ["efficiency", "voltage_ripple_pct", "line_regulation_pct", "load_regulation_pct"]

# Optimization bounds (same as dataset generation)
PARAM_BOUNDS = {
    "L_uH":    (10.0, 500.0),
    "C_uF":    (10.0, 200.0),
    "Fsw_kHz": (10.0, 200.0),
    "R_load":  (5.0, 50.0),
    "Vin":     (36.0, 60.0),
}

# NSGA-II parameters
POP_SIZE = 200
N_GEN = 100
CXPB = 0.8     # Crossover probability
MUTPB = 0.2    # Mutation probability
ETA_CX = 20    # Crossover distribution index
ETA_MUT = 20   # Mutation distribution index

RANDOM_SEED = 42


def load_surrogate_model(model_path="results/best_model.pkl", scaler_path="results/scaler.pkl"):
    """Load trained surrogate model and scaler."""
    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    print(f"Loaded surrogate model from {model_path}")
    return model, scaler


def setup_nsga2():
    """Configure DEAP NSGA-II framework."""
    # 4 objectives: maximize efficiency, minimize ripple, line_reg, load_reg
    # DEAP minimizes by default, so we negate efficiency
    if not hasattr(creator, "FitnessMulti"):
        creator.create("FitnessMulti", base.Fitness, weights=(1.0, -1.0, -1.0, -1.0))
    if not hasattr(creator, "Individual"):
        creator.create("Individual", list, fitness=creator.FitnessMulti)

    toolbox = base.Toolbox()

    # Parameter bounds as lists
    bounds_low = [PARAM_BOUNDS[k][0] for k in FEATURE_COLS]
    bounds_high = [PARAM_BOUNDS[k][1] for k in FEATURE_COLS]

    # Individual generator
    def create_individual():
        ind = [np.random.uniform(lo, hi) for lo, hi in zip(bounds_low, bounds_high)]
        return creator.Individual(ind)

    toolbox.register("individual", create_individual)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)

    # Genetic operators
    toolbox.register("mate", tools.cxSimulatedBinaryBounded,
                     low=bounds_low, up=bounds_high, eta=ETA_CX)
    toolbox.register("mutate", tools.mutPolynomialBounded,
                     low=bounds_low, up=bounds_high, eta=ETA_MUT, indpb=1.0/len(FEATURE_COLS))
    toolbox.register("select", tools.selNSGA2)

    return toolbox, bounds_low, bounds_high


def evaluate_surrogate(individual, model, scaler):
    """
    Fitness function using surrogate model.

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

    # Penalize unrealistic values
    if efficiency < 0 or efficiency > 100:
        efficiency = 0.0
    if ripple < 0:
        ripple = 100.0

    return (efficiency, ripple, line_reg, load_reg)


def run_optimization(model, scaler, output_dir="results"):
    """
    Run NSGA-II multi-objective optimization.

    Returns
    -------
    pd.DataFrame : Pareto-optimal solutions
    """
    os.makedirs(output_dir, exist_ok=True)
    np.random.seed(RANDOM_SEED)

    toolbox, bounds_low, bounds_high = setup_nsga2()
    toolbox.register("evaluate", evaluate_surrogate, model=model, scaler=scaler)

    # Initialize population
    pop = toolbox.population(n=POP_SIZE)

    # Evaluate initial population
    fitnesses = [toolbox.evaluate(ind) for ind in pop]
    for ind, fit in zip(pop, fitnesses):
        ind.fitness.values = fit

    # Assign initial crowding distance (required by selTournamentDCD)
    pop = toolbox.select(pop, len(pop))

    # Statistics
    stats = tools.Statistics(lambda ind: ind.fitness.values)
    stats.register("avg", lambda x: np.mean(x, axis=0))
    stats.register("min", lambda x: np.min(x, axis=0))
    stats.register("max", lambda x: np.max(x, axis=0))

    # Hall of fame (Pareto front)
    hof = tools.ParetoFront()

    print(f"\n{'='*60}")
    print(f"NSGA-II Optimization: {POP_SIZE} pop × {N_GEN} gen")
    print(f"{'='*60}")

    # Run NSGA-II
    logbook = tools.Logbook()
    logbook.header = ["gen", "nevals"]

    for gen in range(N_GEN):
        # Select and clone offspring
        offspring = tools.selTournamentDCD(pop, len(pop))
        offspring = [toolbox.clone(ind) for ind in offspring]

        # Apply crossover and mutation
        for i in range(0, len(offspring) - 1, 2):
            if np.random.random() < CXPB:
                toolbox.mate(offspring[i], offspring[i+1])
                del offspring[i].fitness.values
                del offspring[i+1].fitness.values

        for ind in offspring:
            if np.random.random() < MUTPB:
                toolbox.mutate(ind)
                del ind.fitness.values

        # Evaluate invalid individuals
        invalid_ind = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = [toolbox.evaluate(ind) for ind in invalid_ind]
        for ind, fit in zip(invalid_ind, fitnesses):
            ind.fitness.values = fit

        # Select next generation
        pop = toolbox.select(pop + offspring, POP_SIZE)
        hof.update(pop)

        if (gen + 1) % 20 == 0:
            record = stats.compile(pop)
            avg_eff = record["avg"][0]
            avg_rip = record["avg"][1]
            print(f"  Gen {gen+1:3d}: avg_eff={avg_eff:.2f}%, avg_ripple={avg_rip:.4f}%, "
                  f"pareto_size={len(hof)}")

    print(f"\nOptimization complete. Pareto front size: {len(hof)}")

    # Extract Pareto front
    pareto_solutions = extract_pareto_front(hof, model, scaler)

    # Validate with analytical model
    pareto_validated = validate_with_analytical(pareto_solutions)

    # Save results
    pareto_validated.to_csv(os.path.join(output_dir, "pareto_front.csv"), index=False)
    print(f"Saved: pareto_front.csv ({len(pareto_validated)} solutions)")

    # Find and display top solutions
    display_top_solutions(pareto_validated, output_dir)

    return pareto_validated


def extract_pareto_front(hof, model, scaler):
    """Convert Pareto front individuals to DataFrame."""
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
    """Validate surrogate predictions with analytical model."""
    print("\nValidating Pareto solutions with analytical model...")

    validated = []
    for _, row in df_pareto.iterrows():
        conv = BuckConverter(
            Vin=row["Vin"],
            Vout_target=24.0,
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

        # Prediction error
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
    """Display and save top solutions for different priorities."""
    print(f"\n{'='*60}")
    print("Top Optimized Solutions")
    print(f"{'='*60}")

    top_solutions = {}

    # Best efficiency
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

    # Lowest ripple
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

    # Best balanced (weighted score)
    df_temp = df.copy()
    # Normalize each objective to [0, 1]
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

    # Compare with baseline design
    print(f"\n[Baseline Design (from schematic)]")
    baseline = BuckConverter(Vin=48, Vout_target=24, L=100e-6, C=51e-6, Fsw=20e3, R_load=10)
    br = baseline.evaluate()
    print(f"  L=100µH, C=51µF, Fsw=20kHz, R=10Ω, Vin=48V")
    print(f"  η={br['efficiency']:.2f}%, "
          f"ripple={br['voltage_ripple_pct']:.4f}%, "
          f"line_reg={br['line_regulation_pct']:.4f}%, "
          f"load_reg={br['load_regulation_pct']:.4f}%")
    top_solutions["baseline"] = br

    # Save top solutions
    with open(os.path.join(output_dir, "top_solutions.json"), "w") as f:
        json.dump({k: {kk: float(vv) if isinstance(vv, (np.floating, float)) else vv
                       for kk, vv in v.items()}
                   for k, v in top_solutions.items()}, f, indent=2, default=str)
    print(f"\nSaved: top_solutions.json")


if __name__ == "__main__":
    model, scaler = load_surrogate_model()
    pareto_df = run_optimization(model, scaler, output_dir="results")
    print(f"\nPareto front: {len(pareto_df)} solutions")
