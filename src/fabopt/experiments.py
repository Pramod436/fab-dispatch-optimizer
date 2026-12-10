"""CLI: python -m fabopt.experiments {bench,minifab,whatif,hotlot,generated,opcurve,variability,all}  ->  results/*.csv, results/*.png"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from job_shop_lib import JobShopInstance, Operation
from job_shop_lib.generation import GeneralInstanceGenerator, create_release_dates_matrix

from . import benchmarks as bm
from . import kpis, plots
from .cpsat_model import solve_cpsat
from .minifab import FabConfig, generate_fab
from .rules import FAB_RULES, run_fab_rule

RESULTS = Path("results")


def run_bench(time_limit_s: float = 30) -> None:
    RESULTS.mkdir(exist_ok=True)
    df = bm.add_reductions(bm.run_benchmarks(time_limit_s))
    df.to_csv(RESULTS / "benchmark.csv", index=False)
    print(df[["instance", "optimum", "SPT", "MWKR", "FCFS", "CP-SAT"]].to_string(index=False))
    print(bm.summarize(df))
    plots.plot_makespan_bars(df, str(RESULTS / "benchmark_makespan.png"))
    ft10 = bm.load_benchmark_instance("ft10")
    fcfs = bm.run_rule(ft10, bm.RULES["FCFS"])
    plots.plot_schedule_gantt(fcfs, f"ft10 - FCFS dispatching (makespan {fcfs.makespan()})",
                              str(RESULTS / "gantt_ft10_fcfs.png"))
    cpsat, _ = bm.run_cpsat(ft10, time_limit_s)
    plots.plot_schedule_gantt(cpsat, f"ft10 - CP-SAT (makespan {cpsat.makespan()})",
                              str(RESULTS / "gantt_ft10_cpsat.png"))


SEEDS = range(5)


def _kpi_row(label: str, schedule, **extra) -> dict:
    return {"rule": label, **kpis.summary(schedule), **extra}


def run_minifab(cpsat_s: float = 20) -> None:
    """Rule comparison on the mini-fab over 5 seeds, plus CP-SAT (makespan and tardiness)."""
    RESULTS.mkdir(exist_ok=True)
    rows = []
    for seed in SEEDS:
        inst = generate_fab(FabConfig(seed=seed))
        for rule in FAB_RULES:
            rows.append(_kpi_row(rule, run_fab_rule(inst, rule), seed=seed))
        rows.append(_kpi_row("CP-SAT (makespan)", solve_cpsat(inst, "makespan", cpsat_s), seed=seed))
        rows.append(_kpi_row("CP-SAT (tardiness)", solve_cpsat(inst, "tardiness", cpsat_s), seed=seed))
        if seed == 1:  # showcase schedules for README / dashboard
            edd = run_fab_rule(inst, "EDD")
            plots.plot_fab_gantt(edd, "Mini-fab - EDD rule", str(RESULTS / "fab_gantt_edd.png"))
            plots.plot_utilization(edd, "Tool utilization - EDD rule", str(RESULTS / "fab_utilization.png"))
            plots.plot_wip(edd, "Work in progress - EDD rule", str(RESULTS / "fab_wip.png"))
            ct = solve_cpsat(inst, "tardiness", cpsat_s)
            plots.plot_fab_gantt(ct, "Mini-fab - CP-SAT (min tardiness)", str(RESULTS / "fab_gantt_cpsat.png"))
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "minifab_rules.csv", index=False)
    table = df.groupby("rule", sort=False)[
        ["makespan", "avg_cycle_time", "p90_cycle_time", "on_time_pct", "total_tardiness", "bottleneck_util"]
    ].mean().round(1)
    table.to_csv(RESULTS / "minifab_rules_mean.csv")
    print(table)
    plots.plot_rule_kpis(table, str(RESULTS / "fab_rule_kpis.png"))


def run_whatif(rule: str = "EDD") -> None:
    """Bottleneck what-if: add a second LITHO tool and see what changes."""
    rows = []
    for litho in (1, 2):
        for seed in SEEDS:
            cfg = FabConfig(seed=seed, tools={"DEP": 2, "LITHO": litho, "ETCH": 2, "CMP": 1, "METRO": 1})
            rows.append({"litho_tools": litho, "seed": seed, **kpis.summary(run_fab_rule(generate_fab(cfg), rule))})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "whatif_litho.csv", index=False)
    table = df.groupby("litho_tools")[
        ["makespan", "avg_cycle_time", "on_time_pct", "total_tardiness", "bottleneck_util"]
    ].mean().round(1)
    table["bottleneck"] = df.groupby("litho_tools")["bottleneck"].agg(lambda s: s.mode()[0])
    table.to_csv(RESULTS / "whatif_litho_mean.csv")
    print(table)
    cfg1 = FabConfig(seed=1)
    cfg2 = FabConfig(seed=1, tools={"DEP": 2, "LITHO": 2, "ETCH": 2, "CMP": 1, "METRO": 1})
    plots.plot_utilization(run_fab_rule(generate_fab(cfg1), rule), "1 LITHO tool", str(RESULTS / "whatif_util_1litho.png"))
    plots.plot_utilization(run_fab_rule(generate_fab(cfg2), rule), "2 LITHO tools", str(RESULTS / "whatif_util_2litho.png"))


def run_hotlot(cpsat_s: float = 20) -> None:
    """Two hot lots (weight 5, tight due dates): do priority rules protect them?"""
    rows = []
    for seed in range(3):
        inst = generate_fab(FabConfig(seed=seed, hot_lots=2))
        weights = [lot["weight"] for lot in inst.metadata["lots"]]
        schedules = {r: run_fab_rule(inst, r) for r in ("FCFS", "EDD", "HOT")}
        schedules["CP-SAT (weighted tardiness)"] = solve_cpsat(inst, "tardiness", cpsat_s, weights=weights)
        for label, s in schedules.items():
            lots = kpis.lot_table(s)
            hot, cold = lots[lots["hot"]], lots[~lots["hot"]]
            rows.append({
                "rule": label, "seed": seed,
                "hot_cycle_time": hot["cycle_time"].mean(), "hot_tardiness": hot["tardiness"].mean(),
                "other_cycle_time": cold["cycle_time"].mean(), "other_tardiness": cold["tardiness"].mean(),
                "weighted_tardiness": int((lots["tardiness"] * lots["weight"]).sum()),
            })
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "hotlot.csv", index=False)
    table = df.groupby("rule", sort=False).mean(numeric_only=True).drop(columns="seed").round(1)
    table.to_csv(RESULTS / "hotlot_mean.csv")
    print(table)


def _tardiness(schedule) -> int:
    ends: dict[int, int] = {}
    for ops in schedule.schedule:
        for s in ops:
            ends[s.job_id] = max(ends.get(s.job_id, 0), s.end_time)
    return sum(max(0, e - schedule.instance.jobs[j][-1].due_date) for j, e in ends.items())


def run_generated(n: int = 10, cpsat_s: float = 10) -> None:
    """Generated 10x5 instances with release dates (makespan) and due dates (tardiness)."""
    import random

    rows = []
    for seed in range(n):
        base = GeneralInstanceGenerator(num_jobs=10, num_machines=5, duration_range=(5, 30), seed=seed).generate()
        rel = create_release_dates_matrix(base.duration_matrix, rng=random.Random(seed))
        rng = random.Random(1000 + seed)
        jobs = []
        for j, job in enumerate(base.jobs):
            raw = sum(op.duration for op in job)
            due = rel[j][0] + round(rng.uniform(1.5, 2.5) * raw)
            jobs.append([
                Operation(op.machine_id, op.duration, release_date=rel[j][k],
                          due_date=due if k == len(job) - 1 else None)
                for k, op in enumerate(job)
            ])
        inst = JobShopInstance(jobs, name=f"gen{seed}")
        row = {"instance": inst.name}
        for rule in FAB_RULES:
            s = run_fab_rule(inst, rule)
            row[f"{rule}_makespan"], row[f"{rule}_tardiness"] = s.makespan(), _tardiness(s)
        lib, _ = bm.run_cpsat(inst, cpsat_s)  # library solver respects release dates
        row["CP-SAT_makespan"] = lib.makespan()
        row["CP-SAT_tardiness"] = _tardiness(solve_cpsat(inst, "tardiness", cpsat_s))
        rows.append(row)
    df = pd.DataFrame(rows)
    for rule in ("SPT", "FCFS", "MWKR", "EDD", "CR"):
        df[f"{rule}_makespan_red_pct"] = ((df[f"{rule}_makespan"] - df["CP-SAT_makespan"]) / df[f"{rule}_makespan"] * 100).round(1)
    df.to_csv(RESULTS / "generated_release_due.csv", index=False)
    print(df[[c for c in df.columns if c.endswith("_red_pct")]].mean().round(1))
    print(df[[c for c in df.columns if c.endswith("_tardiness")]].mean().round(1))


LOAD_POINTS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2)
LITHO_MINUTES_PER_LOT = 175  # nominal: ~3.5 layers x ~50 min at LITHO


def run_opcurve(n_lots: int = 40) -> None:
    """Operating curve: how cycle time explodes as load approaches the bottleneck's capacity.

    Offered load = arrival rate relative to ONE litho tool's capacity, set via the arrival window:
    window = n_lots * nominal LITHO minutes per lot / load. The same arrival rates are run with 1 and 2
    LITHO tools, so the second tool shifts the curve to the right.
    """
    from .minifab import tool_ids

    rows = []
    for litho in (1, 2):
        for load in LOAD_POINTS:
            spread = round(n_lots * LITHO_MINUTES_PER_LOT / load)
            for seed in SEEDS:
                cfg = FabConfig(seed=seed, n_lots=n_lots, release_spread=spread,
                                tools={"DEP": 2, "LITHO": litho, "ETCH": 2, "CMP": 1, "METRO": 1})
                inst = generate_fab(cfg)
                litho_ids = set(tool_ids(cfg.tools)["LITHO"])
                actual = sum(op.duration for j in inst.jobs for op in j if set(op.machines) == litho_ids) / spread
                for rule in ("FIFO", "EDD"):
                    s = run_fab_rule(inst, rule)
                    lots, tools = kpis.lot_table(s), kpis.tool_table(s)
                    rows.append({
                        "rule": rule, "litho_tools": litho, "offered_load": load, "actual_load": round(actual, 2),
                        "seed": seed, "x_factor": lots["x_factor"].mean(),
                        "avg_cycle_time": lots["cycle_time"].mean(),
                        "p90_cycle_time": lots["cycle_time"].quantile(0.9),
                        "litho_util": tools[tools["group"] == "LITHO"]["utilization"].mean(),
                    })
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "opcurve.csv", index=False)
    table = df.groupby(["rule", "litho_tools", "offered_load"]).mean(numeric_only=True)[
        ["x_factor", "avg_cycle_time", "p90_cycle_time", "litho_util"]].round(2)
    print(table.to_string())
    plots.plot_operating_curve(df, str(RESULTS / "operating_curve.png"))


def run_variability() -> None:
    """How robust is each rule when processing times are noisy and LITHO goes down for maintenance?"""
    conditions = {}
    for cv in (0.0, 0.25, 0.5):
        for pm in (None, (700, 240)):
            conditions[f"cv={cv}" + (", PM" if pm else "")] = (cv, pm)
    rows = []
    for label, (cv, pm) in conditions.items():
        for seed in SEEDS:
            inst = generate_fab(FabConfig(seed=seed, duration_cv=cv, litho_pm=pm))
            for rule in ("FIFO", "SPT", "EDD", "CR"):
                s = run_fab_rule(inst, rule)
                lots = kpis.lot_table(s)
                k = kpis.summary(s)
                rows.append({
                    "condition": label, "cv": cv, "pm": bool(pm), "rule": rule, "seed": seed,
                    "avg_cycle_time": k["avg_cycle_time"], "std_cycle_time": float(lots["cycle_time"].std()),
                    "p90_cycle_time": k["p90_cycle_time"], "on_time_pct": k["on_time_pct"],
                    "total_tardiness": k["total_tardiness"],
                })
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "variability.csv", index=False)
    cols = ["avg_cycle_time", "std_cycle_time", "p90_cycle_time", "on_time_pct", "total_tardiness"]
    table = df.groupby(["condition", "rule"], sort=False)[cols].mean().round(1)
    # seed-to-seed spread of the average cycle time: how unpredictable the outcome is for a given rule
    table["seed_std_avg_ct"] = df.groupby(["condition", "rule"], sort=False)["avg_cycle_time"].std().round(1)
    table.to_csv(RESULTS / "variability_mean.csv")
    print(table.to_string())
    plots.plot_variability(df, str(RESULTS / "variability.png"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=["bench", "minifab", "whatif", "hotlot", "generated", "opcurve", "variability", "all"])
    args = parser.parse_args()
    chosen = args.experiment
    if chosen in ("bench", "all"):
        run_bench()
    if chosen in ("minifab", "all"):
        run_minifab()
    if chosen in ("whatif", "all"):
        run_whatif()
    if chosen in ("hotlot", "all"):
        run_hotlot()
    if chosen in ("generated", "all"):
        run_generated()
    if chosen in ("opcurve", "all"):
        run_opcurve()
    if chosen in ("variability", "all"):
        run_variability()


if __name__ == "__main__":
    main()
