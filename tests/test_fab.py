import pytest
from job_shop_lib import JobShopInstance, Operation

from fabopt import kpis
from fabopt.cpsat_model import solve_cpsat
from fabopt.minifab import FabConfig, generate_fab, tool_ids
from fabopt.rules import FAB_RULES, run_fab_rule


def assert_valid_fab(schedule):
    """No tool overlap, lots run in route order, nothing starts before its release date."""
    for ops in schedule.schedule:
        ops = sorted(ops, key=lambda s: s.start_time)
        for a, b in zip(ops, ops[1:]):
            assert a.end_time <= b.start_time
    by_lot = {}
    for ops in schedule.schedule:
        for s in ops:
            by_lot.setdefault(s.job_id, []).append(s)
    for ops in by_lot.values():
        ops.sort(key=lambda s: s.operation.position_in_job)
        assert ops[0].start_time >= ops[0].operation.release_date
        for a, b in zip(ops, ops[1:]):
            assert a.end_time <= b.start_time


@pytest.fixture(scope="module")
def fab():
    return generate_fab(FabConfig(seed=3, n_lots=8))


def test_generator_is_seeded_and_reentrant(fab):
    again = generate_fab(FabConfig(seed=3, n_lots=8))
    assert [[o.duration for o in j] for j in fab.jobs] == [[o.duration for o in j] for j in again.jobs]
    litho = set(tool_ids(fab.metadata["tools"])["LITHO"])
    lot0 = fab.jobs[0]
    visits = sum(1 for op in lot0 if set(op.machines) == litho)
    assert visits >= 3  # one LITHO visit per layer


@pytest.mark.parametrize("rule", FAB_RULES)
def test_every_rule_gives_valid_schedule(fab, rule):
    assert_valid_fab(run_fab_rule(fab, rule))


def test_cpsat_fab_schedule_valid_and_not_worse_than_rules(fab):
    s = solve_cpsat(fab, "makespan", 10)
    assert_valid_fab(s)
    assert s.makespan() <= min(run_fab_rule(fab, r).makespan() for r in FAB_RULES)


def test_kpis_on_hand_checked_toy():
    # 1 tool group with 1 tool; lot0 runs 0-10, lot1 (released 0, due 12) runs 10-20 -> 8 late
    inst = JobShopInstance(
        [[Operation([0], 10, due_date=50)], [Operation([0], 10, due_date=12)]],
        name="toy",
        lots=[
            {"lot": 0, "product": "A", "release": 0, "due": 50, "weight": 1, "hot": False, "raw_time": 10},
            {"lot": 1, "product": "A", "release": 0, "due": 12, "weight": 1, "hot": False, "raw_time": 10},
        ],
        tools={"DEP": 1},
    )
    s = run_fab_rule(inst, "FCFS")
    k = kpis.summary(s)
    assert k["makespan"] == 20
    assert k["avg_cycle_time"] == 15.0
    assert k["on_time_pct"] == 50.0
    assert k["total_tardiness"] == 8
    assert kpis.tool_table(s).loc[0, "utilization"] == 1.0
    assert kpis.bottleneck(kpis.tool_table(s)) == "DEP"


def test_second_litho_moves_bottleneck():
    cfg = FabConfig(seed=1, tools={"DEP": 2, "LITHO": 2, "ETCH": 2, "CMP": 1, "METRO": 1})
    tools = kpis.tool_table(run_fab_rule(generate_fab(cfg), "EDD"))
    assert kpis.bottleneck(tools) != "LITHO"


def test_fifo_serves_earlier_arrival_first_even_with_higher_job_id():
    # one tool; lot 0 arrives at t=5, lot 1 at t=0 -> FIFO must run lot 1 first
    inst = JobShopInstance(
        [[Operation([0], 10, release_date=5, due_date=99)], [Operation([0], 10, release_date=0, due_date=99)]],
        name="fifo",
        lots=[
            {"lot": 0, "product": "A", "release": 5, "due": 99, "weight": 1, "hot": False, "raw_time": 10},
            {"lot": 1, "product": "A", "release": 0, "due": 99, "weight": 1, "hot": False, "raw_time": 10},
        ],
        tools={"DEP": 1},
    )
    start = {x.job_id: x.start_time for m in run_fab_rule(inst, "FIFO").schedule for x in m}
    assert start[1] == 0 and start[0] == 10


def test_zero_duration_cv_reproduces_original_instance():
    a = generate_fab(FabConfig(seed=2))
    b = generate_fab(FabConfig(seed=2, duration_cv=0.0))
    assert [[o.duration for o in j] for j in a.jobs] == [[o.duration for o in j] for j in b.jobs]


def test_duration_noise_keeps_mean_and_changes_spread():
    import statistics

    base = [o.duration for j in generate_fab(FabConfig(seed=2, n_lots=40)).jobs for o in j]
    noisy = [o.duration for j in generate_fab(FabConfig(seed=2, n_lots=40, duration_cv=0.5)).jobs for o in j]
    assert abs(statistics.mean(noisy) - statistics.mean(base)) / statistics.mean(base) < 0.1
    assert statistics.pstdev(noisy) > statistics.pstdev(base)


@pytest.mark.parametrize("rule", FAB_RULES)
def test_pm_job_excluded_from_lots_and_starts_on_time(rule):
    inst = generate_fab(FabConfig(seed=2, litho_pm=(700, 240)))
    pm = inst.metadata["pm_job"]
    assert len(inst.metadata["lots"]) == inst.num_jobs - 1
    s = run_fab_rule(inst, rule)
    pm_op = next(x for m in s.schedule for x in m if x.job_id == pm)
    assert pm_op.start_time >= 700
    assert len(kpis.lot_table(s)) == inst.num_jobs - 1
    for ops in s.schedule:  # PM must never overlap a production lot on the same tool
        ops = sorted(ops, key=lambda x: x.start_time)
        assert all(a.end_time <= b.start_time for a, b in zip(ops, ops[1:]))
