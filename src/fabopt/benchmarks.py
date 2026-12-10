"""Experiment 1: dispatching rules vs OR-Tools CP-SAT on standard job shop benchmarks."""
from __future__ import annotations

import time

import pandas as pd
from job_shop_lib import JobShopInstance, Schedule
from job_shop_lib.benchmarking import load_benchmark_instance
from job_shop_lib.constraint_programming import ORToolsSolver
from job_shop_lib.dispatching.rules import DispatchingRuleSolver

INSTANCES = ["ft06", "ft10", "ft20", "la01", "la02", "la03", "la04", "la05", "la16", "abz5"]

# Rule name used in the CSV -> job_shop_lib rule id
RULES = {
    "SPT": "shortest_processing_time",
    "MWKR": "most_work_remaining",
    "FCFS": "first_come_first_served",
}


def load_instances(names: list[str] = INSTANCES) -> dict[str, JobShopInstance]:
    return {name: load_benchmark_instance(name) for name in names}


def run_rule(instance: JobShopInstance, rule_id: str) -> Schedule:
    return DispatchingRuleSolver(rule_id)(instance)


def run_cpsat(instance: JobShopInstance, time_limit_s: float = 30) -> tuple[Schedule, float]:
    """Solve with CP-SAT (fixed single worker seed is not exposed, so we fix the time limit)."""
    start = time.perf_counter()
    schedule = ORToolsSolver(max_time_in_seconds=time_limit_s)(instance)
    return schedule, time.perf_counter() - start


def run_benchmarks(time_limit_s: float = 30) -> pd.DataFrame:
    """One row per instance: rule makespans, CP-SAT makespan, known optimum."""
    rows = []
    for name, instance in load_instances().items():
        row = {
            "instance": name,
            "jobs": instance.num_jobs,
            "machines": instance.num_machines,
            "optimum": instance.metadata.get("optimum"),
        }
        for label, rule_id in RULES.items():
            row[label] = run_rule(instance, rule_id).makespan()
        schedule, seconds = run_cpsat(instance, time_limit_s)
        row["CP-SAT"] = schedule.makespan()
        row["cpsat_seconds"] = round(seconds, 1)
        rows.append(row)
    return pd.DataFrame(rows)


def add_reductions(df: pd.DataFrame) -> pd.DataFrame:
    """% reduction = (rule makespan - CP-SAT makespan) / rule makespan, per rule."""
    out = df.copy()
    for label in RULES:
        out[f"{label}_reduction_pct"] = ((out[label] - out["CP-SAT"]) / out[label] * 100).round(1)
    out["best_rule"] = out[list(RULES)].min(axis=1)
    out["best_rule_reduction_pct"] = ((out["best_rule"] - out["CP-SAT"]) / out["best_rule"] * 100).round(1)
    return out


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Average % reduction over all instances, per rule and for the best rule per instance."""
    cols = [f"{l}_reduction_pct" for l in RULES] + ["best_rule_reduction_pct"]
    return df[cols].mean().round(1).rename("mean_reduction_pct").to_frame()
