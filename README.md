# fab-dispatch-optimizer

**Which lot should a free tool run next?** This project compares fast dispatching rules (what a fab runs
online) against an exact constraint-programming solver (OR-Tools CP-SAT), first on 10 standard job shop
benchmarks and then on a small semiconductor-fab model with parallel tool groups, re-entrant flow, release
dates, due dates, hot lots and a deliberate bottleneck (lithography).

Built on [job_shop_lib](https://github.com/Pabloo22/job_shop_lib) (MIT) for instances, dispatching rules,
schedules and Gantt plots. Everything else (fab model, due-date rules, KPI engine, own CP-SAT model,
experiments, dashboard) is in this repo. A plain-language walkthrough is in [docs/BUILD_LOG.md](docs/BUILD_LOG.md).

## Results

### 1. Benchmarks: rules vs CP-SAT (10 instances, `results/benchmark.csv`)
CP-SAT (30 s limit) reached the **known optimum on all 10 instances** (each in under 2 s).
`% reduction = (rule makespan - CP-SAT makespan) / rule makespan`, averaged over the 10 instances.

| Comparison | Mean makespan reduction |
|---|---|
| CP-SAT vs SPT | 14.8% |
| CP-SAT vs MWKR | 13.4% |
| CP-SAT vs FCFS | 14.2% |
| CP-SAT vs the **worst** rule per instance | 18.9% |
| CP-SAT vs the **best** rule per instance | 10.2% |

Against the worst rule on each instance, the reduction ranges from 2.8% (la05) to 37.5% (ft06, vs SPT). No single rule wins everywhere.

![benchmarks](results/benchmark_makespan.png)
![ft10 FCFS](results/gantt_ft10_fcfs.png)
![ft10 CP-SAT](results/gantt_ft10_cpsat.png)

### 2. Mini-fab: rule comparison (5 seeds, 16 lots, `results/minifab_rules_mean.csv`)
Tool groups: DEP x2, **LITHO x1**, ETCH x2, CMP x1, METRO x1. Each layer runs DEP, LITHO, ETCH, CMP, METRO,
so lots return to LITHO once per layer (3 or 4 layers).

| Rule | Avg cycle time (min) | On-time lots | Total tardiness (min) |
|---|---|---|---|
| SPT | 1467 | 50.0% | 6629 |
| FCFS | 1906 | 10.0% | 10874 |
| MWKR | 2023 | 6.2% | 12686 |
| EDD (earliest due date) | 1247 | 51.3% | 2491 |
| CR (critical ratio) | 1403 | 32.5% | 2791 |
| CP-SAT, min makespan | 2022 | 6.2% | 12676 |
| CP-SAT, min tardiness | 1298 | 57.5% | 2298 |

- The objective decides the winner: makespan-oriented methods deliver 6-10% on time; due-date-aware ones 50%+.
- EDD is within about 8% of CP-SAT's total tardiness, instantly and without a solver.

![rule KPIs](results/fab_rule_kpis.png)
![mini-fab Gantt](results/fab_gantt_edd.png)
![utilization](results/fab_utilization.png)

### 3. Bottleneck what-if: add a second LITHO tool (EDD, 5 seeds, `results/whatif_litho_mean.csv`)
Makespan 3328 to 2369 min, average cycle time 1247 to 829 min, on-time 51% to 100%.
The bottleneck **moves from LITHO to CMP**.

### 4. Hot lots (2 lots, weight 5, tight due dates; 3 seeds, `results/hotlot_mean.csv`)
Hot-lot cycle time: FCFS 2252, EDD 791, hot-lot-first 774, CP-SAT (weighted tardiness) 747 min.
Other lots' tardiness stays about the same (~225 min).

### 5. Generated instances with release and due dates (10 instances, `results/generated_release_due.csv`)
With release dates, CP-SAT's makespan gain over the rules shrinks to 5-12% (arrival times set the pace), but
on total tardiness CP-SAT averages 19 vs 89-252 for the rules.

## Run it
```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m fabopt.experiments all        # regenerates every CSV and PNG in results/ (~10 min)
pytest -q                               # 17 tests
streamlit run app/streamlit_app.py      # interactive dashboard
```
Individual experiments: `bench`, `minifab`, `whatif`, `hotlot`, `generated`.

## Project layout
| Path | What it does |
|---|---|
| `src/fabopt/benchmarks.py` | 10 benchmarks x {SPT, MWKR, FCFS} vs CP-SAT, % reduction |
| `src/fabopt/minifab.py` | Mini-fab generator: tool groups, re-entrant routes, release/due dates, hot lots |
| `src/fabopt/rules.py` | Library rules + EDD, Critical Ratio, hot-lot-first, earliest-free-tool chooser |
| `src/fabopt/cpsat_model.py` | Own CP-SAT model: parallel tools, release dates, makespan or weighted tardiness |
| `src/fabopt/kpis.py` | Cycle time, on-time %, tardiness, utilization, idle time, bottleneck, WIP |
| `src/fabopt/plots.py`, `experiments.py` | Figures and the experiment CLI |
| `app/streamlit_app.py` | Dashboard |

## Limitations
One bottleneck tool; no tool breakdowns or preventive maintenance; no batching tools (furnaces); no setup
times; no transport (AMHS) delays; 16 lots per scenario; CP-SAT time-limited to 20 s on the fab (best found,
not always proven optimal). The library's FCFS picks the operation earliest in its lot's route, which is not a
true arrival-time queue.

## Future work
Hot-lot priority classes beyond one weight, AMHS transport delays between bays, batch tools, setup times,
tool-down events, reinforcement-learning dispatching (job_shop_lib ships gym environments), and a connection
to an MES/MCS-style event feed.

## Credits
[job_shop_lib](https://github.com/Pabloo22/job_shop_lib) (MIT licence).
