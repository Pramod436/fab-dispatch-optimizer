"""CLI: python -m fabopt.experiments {bench,all}  ->  results/*.csv, results/*.png"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import benchmarks as bm
from . import plots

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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=["bench", "all"])
    args = parser.parse_args()
    if args.experiment in ("bench", "all"):
        run_bench()


if __name__ == "__main__":
    main()
