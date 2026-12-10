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
