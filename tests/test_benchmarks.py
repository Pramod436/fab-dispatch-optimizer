import pytest
from job_shop_lib import Schedule

from fabopt import benchmarks as bm


def assert_valid(schedule: Schedule) -> None:
    """No two ops overlap on a machine; each job's ops run in order."""
    for machine_ops in schedule.schedule:
        ops = sorted(machine_ops, key=lambda s: s.start_time)
        for a, b in zip(ops, ops[1:]):
            assert a.end_time <= b.start_time
    by_job: dict[int, list] = {}
    for machine_ops in schedule.schedule:
        for s in machine_ops:
            by_job.setdefault(s.job_id, []).append(s)
    for ops in by_job.values():
        ops.sort(key=lambda s: s.operation.position_in_job)
        for a, b in zip(ops, ops[1:]):
            assert a.end_time <= b.start_time


@pytest.fixture(scope="module")
def ft06():
    return bm.load_benchmark_instance("ft06")


@pytest.mark.parametrize("rule", list(bm.RULES))
def test_rule_schedules_are_valid(ft06, rule):
    assert_valid(bm.run_rule(ft06, bm.RULES[rule]))


def test_cpsat_reaches_ft06_optimum_and_beats_every_rule(ft06):
    cpsat, _ = bm.run_cpsat(ft06, 10)
    assert_valid(cpsat)
    assert cpsat.makespan() == ft06.metadata["optimum"] == 55
    assert all(bm.run_rule(ft06, r).makespan() >= cpsat.makespan() for r in bm.RULES.values())


def test_reduction_formula():
    import pandas as pd
    df = pd.DataFrame([{"instance": "x", "optimum": 80, "SPT": 100, "MWKR": 120, "FCFS": 110, "CP-SAT": 80}])
    out = bm.add_reductions(df)
    assert out.loc[0, "SPT_reduction_pct"] == 20.0
    assert out.loc[0, "best_rule_reduction_pct"] == 20.0
