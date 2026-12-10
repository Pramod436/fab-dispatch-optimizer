"""Own CP-SAT model: parallel tools per step, release dates, makespan or tardiness objective.

Why not the library solver? ORToolsSolver handles one machine per operation and minimises
makespan only. A fab step can run on any tool in a group, and due dates matter.
"""
from __future__ import annotations

from ortools.sat.python import cp_model
from job_shop_lib import JobShopInstance, Schedule, ScheduledOperation


def solve_cpsat(
    instance: JobShopInstance,
    objective: str = "makespan",
    time_limit_s: float = 30,
    weights: list[int] | None = None,
    seed: int = 0,
) -> Schedule:
    """objective: "makespan" or "tardiness" (sum of weight * max(0, lot end - lot due date)).

    A lot's due date is the due_date of its last operation.
    """
    if objective not in ("makespan", "tardiness"):
        raise ValueError(objective)
    model = cp_model.CpModel()
    horizon = sum(op.duration for job in instance.jobs for op in job) + max(
        (op.release_date for job in instance.jobs for op in job), default=0
    )
    starts, ends, choices = {}, {}, {}
    tool_intervals: dict[int, list] = {}
    for j, job in enumerate(instance.jobs):
        for k, op in enumerate(job):
            s = model.NewIntVar(op.release_date, horizon, f"s{j}_{k}")
            e = model.NewIntVar(0, horizon, f"e{j}_{k}")
            model.Add(e == s + op.duration)
            starts[j, k], ends[j, k] = s, e
            lits = []
            for m in op.machines:
                lit = model.NewBoolVar(f"x{j}_{k}_{m}")
                itv = model.NewOptionalIntervalVar(s, op.duration, e, lit, f"i{j}_{k}_{m}")
                tool_intervals.setdefault(m, []).append(itv)
                choices[j, k, m] = lit
                lits.append(lit)
            model.AddExactlyOne(lits)
            if k > 0:
                model.Add(s >= ends[j, k - 1])
    for intervals in tool_intervals.values():
        model.AddNoOverlap(intervals)

    if objective == "makespan":
        makespan = model.NewIntVar(0, horizon, "makespan")
        model.AddMaxEquality(makespan, [ends[j, len(job) - 1] for j, job in enumerate(instance.jobs)])
        model.Minimize(makespan)
    else:
        weights = weights or [1] * instance.num_jobs
        terms = []
        for j, job in enumerate(instance.jobs):
            due = job[-1].due_date
            if due is None:
                raise ValueError(f"lot {j} has no due_date on its last operation")
            tardy = model.NewIntVar(0, horizon, f"t{j}")
            model.Add(tardy >= ends[j, len(job) - 1] - due)
            terms.append(weights[j] * tardy)
        model.Minimize(sum(terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.random_seed = seed
    solver.parameters.num_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"CP-SAT found no schedule ({solver.StatusName(status)})")

    schedule = Schedule(instance, solver_status=solver.StatusName(status), objective=objective)
    rows = []
    for (j, k), s in starts.items():
        op = instance.jobs[j][k]
        machine = next(m for m in op.machines if solver.Value(choices[j, k, m]))
        rows.append((solver.Value(s), j, k, machine))
    for start, j, k, machine in sorted(rows):
        schedule.add(ScheduledOperation(instance.jobs[j][k], start, machine))
    return schedule
