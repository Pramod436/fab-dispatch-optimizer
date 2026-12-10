"""Day-1 sanity checks on job_shop_lib behaviour we depend on (results go in docs/BUILD_LOG.md)."""
from job_shop_lib import JobShopInstance, Operation
from job_shop_lib.benchmarking import load_benchmark_instance
from job_shop_lib.constraint_programming import ORToolsSolver
from job_shop_lib.dispatching.rules import DispatchingRuleSolver

ft06 = load_benchmark_instance("ft06")
print("ft06 metadata:", ft06.metadata)

# Check 1: does a dispatching rule respect release dates?
inst = JobShopInstance([[Operation(0, 5, release_date=50)], [Operation(0, 5)]], name="rel")
sched = DispatchingRuleSolver("first_come_first_served")(inst)
print("1) release-date starts:", sorted((s.job_id, s.start_time) for m in sched.schedule for s in m))

# Check 2: does ORToolsSolver handle flexible ops + release dates?
flex = JobShopInstance(
    [[Operation([0, 1], 4, release_date=10)], [Operation([0, 1], 4)], [Operation([0, 1], 4)]],
    name="flex",
)
try:
    s2 = ORToolsSolver(max_time_in_seconds=5)(flex)
    print("2) CP-SAT flexible makespan:", s2.makespan(),
          sorted((s.job_id, s.machine_id, s.start_time) for m in s2.schedule for s in m))
except Exception as e:
    print("2) CP-SAT flexible FAILED:", type(e).__name__, e)

# Check 3: can a custom score function see due dates and current time?
from job_shop_lib.dispatching import Dispatcher
from job_shop_lib.dispatching.rules import score_based_rule
seen = {}
def probe(dispatcher, operation=None):
    seen["dispatcher"] = [a for a in dir(dispatcher) if "time" in a or "ready" in a or "available" in a]
    return 0
print("3) Dispatcher time/ready attrs:", [a for a in dir(Dispatcher) if "time" in a or "ready" in a or "available" in a])
