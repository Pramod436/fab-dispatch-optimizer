# Build Log — fab-dispatch-optimizer

A plain-language record of what was built, why, and how to explain it in an interview.

## Step 0 — Setup and API checks

**What I did**
- Installed Python 3.12 (the Mac's default 3.9 is too old for `job_shop_lib`) and created a virtual environment.
- Installed `job-shop-lib 1.7.2`, `ortools`, `matplotlib`, `pandas`, `streamlit`, `pytest`.
- Created the repo skeleton (`src/fabopt/`, `tests/`, `results/`, `docs/`, `app/`).
- Ran `scripts/api_check.py` to test three things the project depends on, *before* building on them.

**What the checks found**

| Check | Result | Consequence |
|---|---|---|
| Do dispatching rules respect release dates (a lot cannot start before it arrives)? | Yes. An op released at t=50 started at t=50. | Library rules are usable for the fab model. |
| Can the library's CP-SAT solver (`ORToolsSolver`) handle *flexible* ops (a step that can run on any tool in a group)? | **No.** It raises an error: only one machine per operation. | Benchmarks (one machine per op) use the library solver. The mini-fab needs a small CP-SAT model of my own (`cpsat_model.py`). |
| Can a custom rule see the current time and per-lot data? | Yes. `Dispatcher` exposes `current_time` and machine availability. | EDD (earliest due date) can be written as a custom rule. |
| Default tool choice for flexible ops | Always picks the *first* tool in the list, so a second tool sits idle. | I pass my own "pick the tool that frees up first" chooser. After that, two jobs ran in parallel on two tools. |

**Why it matters in a fab:** a real tool group (e.g. 2 etchers) lets a lot go to whichever tool frees up first. A rule that ignores the second tool would understate capacity.

**30-second explanation:** "Before building, I tested the library on the exact things a fab needs: release dates, parallel tools, and due-date rules. It handled most of it, but its solver didn't support parallel tools, so I wrote my own CP-SAT model for the fab part."

**Environment note:** the Mac ran out of disk space during setup. I cleared only regenerable caches (pip, Chrome, Homebrew) and installed with `--no-cache-dir`.

## Step 1 — Benchmark experiment (resume bullets 1 and 2)

**What I did**
- Loaded 10 standard job shop benchmarks (`ft06, ft10, ft20, la01–la05, la16, abz5`) from `job_shop_lib`. Each has a known optimal makespan.
- Ran three dispatching rules on each: **SPT** (shortest processing time), **MWKR** (most work remaining), **FCFS** (first come, first served).
- Solved each instance with **OR-Tools CP-SAT** (30 s limit).
- Computed `% reduction = (rule makespan − CP-SAT makespan) / rule makespan`.
- Made a bar chart (makespan ÷ known optimum, so 1.00 = optimal) and Gantt charts for ft10 under FCFS and CP-SAT.
- Added tests: no two ops overlap on a machine, each job runs in order, CP-SAT hits ft06's optimum (55), CP-SAT is never worse than a rule.

**Results (`results/benchmark.csv`)**
- CP-SAT reached the **known optimum on all 10 instances**, each in under 2 seconds.
- Mean makespan reduction vs each rule: SPT 14.8%, MWKR 13.4%, FCFS 14.2%.
- Other ways to slice it: vs the worst rule per instance 18.9%; vs the average of the three rules 14.6%; vs the best rule per instance 10.2%.
- The best rule is still about 11.8% above the optimum on average. No single rule wins everywhere (SPT is worst on ft06 but best on ft20).

**About the resume's "about 20%":** the measured figures are above. The only slice near 20% is "vs the worst rule per instance" (18.9%). Say exactly which comparison you mean in the interview, e.g. "about 14% on average versus any single rule, up to 37% on individual instances."

**Library note:** in v1.7.2 the Gantt function is `job_shop_lib.visualization.gantt.plot_gantt_chart`. The README import path is outdated.

**Why it matters in a fab:** dispatching rules are what a fab actually runs. They decide in milliseconds which lot a free tool takes next. A solver finds a much better plan but needs the whole problem up front. The gap between them shows what a good rule leaves on the table.

**30-second explanation:** "I compared three standard dispatching rules against an exact CP-SAT solver on 10 benchmark job shops. CP-SAT hit the known optimum on all of them. The rules were 10–15% above optimal on average, and no rule won everywhere, which is why fabs tune rules per tool group and objective."
