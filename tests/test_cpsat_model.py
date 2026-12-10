from job_shop_lib import JobShopInstance, Operation

from fabopt.benchmarks import load_benchmark_instance
from fabopt.cpsat_model import solve_cpsat


def test_own_model_matches_known_optimum_on_ft06():
    assert solve_cpsat(load_benchmark_instance("ft06"), "makespan", 10).makespan() == 55


def test_parallel_tools_are_used_and_release_dates_respected():
    inst = JobShopInstance(
        [[Operation([0, 1], 4, release_date=10)], [Operation([0, 1], 4)], [Operation([0, 1], 4)], [Operation([0, 1], 4)]],
        name="flex",
    )
    s = solve_cpsat(inst, "makespan", 5)
    rows = [x for m in s.schedule for x in m]
    assert all(x.start_time >= x.operation.release_date for x in rows)
    assert s.makespan() == 14  # job 0 released at 10 -> ends 14; the other 3 fit on 2 tools by t=8
    assert {x.machine_id for x in rows} == {0, 1}


def test_tardiness_objective_prefers_urgent_lot():
    # one tool, two lots; lot 1 is due earlier so it should go first
    inst = JobShopInstance(
        [[Operation(0, 5, due_date=100)], [Operation(0, 5, due_date=5)]], name="tard"
    )
    s = solve_cpsat(inst, "tardiness", 5)
    start = {x.job_id: x.start_time for m in s.schedule for x in m}
    assert start[1] == 0
