"""Dispatching rules for the fab: library rules plus custom due-date-aware rules.

A rule scores every lot (job); the lot with the highest score among those waiting for a tool
goes next. The tool-chooser sends a lot to whichever tool in its group frees up first.
"""
from __future__ import annotations

from job_shop_lib import JobShopInstance, Schedule
from job_shop_lib.dispatching import Dispatcher
from job_shop_lib.dispatching.rules import (
    DispatchingRuleSolver,
    first_come_first_served_rule,
    most_work_remaining_rule,
    score_based_rule,
    shortest_processing_time_rule,
)

LIBRARY_RULES = {
    "SPT": "shortest_processing_time",
    "FCFS": "first_come_first_served",
    "MWKR": "most_work_remaining",
}


def earliest_free_tool(dispatcher: Dispatcher, operation) -> int:
    """Pick the tool in the group that becomes available first (parallel-tool aware)."""
    avail = dispatcher.machine_next_available_time
    return min(operation.machines, key=lambda m: avail[m])


def _lot_due(dispatcher: Dispatcher, job_id: int) -> int:
    return dispatcher.instance.jobs[job_id][-1].due_date


def _remaining_time(dispatcher: Dispatcher, job_id: int) -> int:
    ops = dispatcher.instance.jobs[job_id]
    return sum(op.duration for op in ops[dispatcher.job_next_operation_index[job_id]:])


def edd_score(dispatcher: Dispatcher) -> list[float]:
    """Earliest Due Date: the lot whose due date is closest goes first."""
    return [-_lot_due(dispatcher, j) for j in range(dispatcher.instance.num_jobs)]


def critical_ratio_score(dispatcher: Dispatcher) -> list[float]:
    """Critical Ratio = time left until due / work left. Smaller = more urgent."""
    now = dispatcher.current_time()
    scores = []
    for j in range(dispatcher.instance.num_jobs):
        rem = max(_remaining_time(dispatcher, j), 1)
        scores.append(-((_lot_due(dispatcher, j) - now) / rem))
    return scores


def hot_lot_first_score(dispatcher: Dispatcher) -> list[float]:
    """Hot (high-weight) lots first; ties broken by earliest due date."""
    lots = dispatcher.instance.metadata["lots"]
    due = edd_score(dispatcher)
    return [(lots[j]["weight"] if j < len(lots) else 0) * 1_000_000 + due[j] for j in range(dispatcher.instance.num_jobs)]


def fifo_score(dispatcher: Dispatcher) -> list[float]:
    """True FIFO: the lot that joined the queue earliest goes first.

    Queue-arrival time = when the lot's previous step ended (or its release date for the first step).
    The library's own FCFS instead picks the op earliest in its lot's route, which is not arrival order.
    """
    inst = dispatcher.instance
    scores = []
    for j in range(inst.num_jobs):
        k = dispatcher.job_next_operation_index[j]
        if k >= len(inst.jobs[j]):
            scores.append(float("-inf"))  # finished lot: never chosen
            continue
        arrival = max(dispatcher.job_next_available_time[j], inst.jobs[j][k].release_date)
        scores.append(-arrival - j * 1e-6)  # lower job id wins ties
    return scores


CUSTOM_RULES = {"FIFO": fifo_score, "EDD": edd_score, "CR": critical_ratio_score, "HOT": hot_lot_first_score}
FAB_RULES = list(LIBRARY_RULES) + ["FIFO", "EDD", "CR"]  # HOT only used in the hot-lot experiment


_LIBRARY_RULE_FUNCTIONS = {
    "SPT": shortest_processing_time_rule,
    "FCFS": first_come_first_served_rule,
    "MWKR": most_work_remaining_rule,
}


def with_maintenance_priority(rule, pm_job: int):
    """Wrap a rule so a waiting planned-maintenance job always goes first (PM beats production)."""

    def wrapped(dispatcher: Dispatcher):
        waiting = dispatcher.available_operations()
        for op in waiting:
            if op.job_id == pm_job:
                return op
        return rule(dispatcher)

    return wrapped


def run_fab_rule(instance: JobShopInstance, rule: str) -> Schedule:
    pm_job = instance.metadata.get("pm_job")
    if pm_job is None and rule in LIBRARY_RULES:
        solver = DispatchingRuleSolver(LIBRARY_RULES[rule], machine_chooser=earliest_free_tool)
    else:
        base = _LIBRARY_RULE_FUNCTIONS[rule] if rule in LIBRARY_RULES else score_based_rule(CUSTOM_RULES[rule])
        if pm_job is not None:
            base = with_maintenance_priority(base, pm_job)
        solver = DispatchingRuleSolver(base, machine_chooser=earliest_free_tool)
    return solver(instance)
