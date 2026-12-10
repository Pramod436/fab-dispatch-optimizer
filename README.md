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
| FIFO (true arrival order) | 1597 | 18.8% | 6534 |
| EDD (earliest due date) | 1247 | 51.3% | 2491 |
| CR (critical ratio) | 1403 | 32.5% | 2791 |
| CP-SAT, min makespan | 2025 | 10.0% | 12787 |
| CP-SAT, min tardiness | 1307 | 56.2% | 2312 |

- The objective decides the winner: makespan-oriented methods deliver 6-10% on time; due-date-aware ones 50%+.
- EDD is within about 8% of CP-SAT's total tardiness (2491 vs 2312), instantly and without a solver.
- True FIFO beats the library's FCFS (which picks the op earliest in its lot's route, not arrival order): 18.8% vs 10.0% on time.

![rule KPIs](results/fab_rule_kpis.png)
![mini-fab Gantt](results/fab_gantt_edd.png)
![utilization](results/fab_utilization.png)

### 3. Bottleneck what-if: add a second LITHO tool (EDD, 5 seeds, `results/whatif_litho_mean.csv`)
Makespan 3328 to 2369 min, average cycle time 1247 to 829 min, on-time 51% to 100%.
The bottleneck **moves from LITHO to CMP**.

### 4. Hot lots (2 lots, weight 5, tight due dates; 3 seeds, `results/hotlot_mean.csv`)
Hot-lot cycle time: FCFS 2252, EDD 791, hot-lot-first 774, CP-SAT (weighted tardiness) 754 min.
Other lots' tardiness stays about the same (~225 min).

### 5. Generated instances with release and due dates (10 instances, `results/generated_release_due.csv`)
With release dates, CP-SAT's makespan gain over the rules shrinks to 5-12% (arrival times set the pace), but
on total tardiness CP-SAT averages 19 vs 89-252 for the rules.

### 6. Operating curve: cycle time vs load (40 lots, 5 seeds, `results/opcurve.csv`)
Load = arrival rate as a fraction of **one** LITHO tool's capacity (so 1.0 means the bottleneck is just saturated).
The X-factor is cycle time divided by raw process time.

| Offered load | FIFO, 1 LITHO | EDD, 1 LITHO | FIFO, 2 LITHO | EDD, 2 LITHO |
|---|---|---|---|---|
| 0.5 | 1.15 | 1.13 | 1.04 | 1.04 |
| 0.8 | 1.56 | 1.41 | 1.07 | 1.07 |
| 1.0 | 2.44 | 1.94 | 1.12 | 1.11 |
| 1.2 | 2.87 | 2.21 | 1.18 | 1.15 |

Cycle time bends upward from about 0.7-0.8 load. At full load EDD's average cycle time is 20% below FIFO's (1205 vs 1505 min).
A second LITHO tool keeps the X-factor under 1.2 across the whole range. The rise is smoother than the textbook
hockey stick because 40 lots over a finite window never reach steady state.

![operating curve](results/operating_curve.png)

### 7. Variability: noisy process times and a LITHO maintenance window (`results/variability_mean.csv`)
Six conditions: process-time noise (coefficient of variation 0, 0.25, 0.5; same mean) x without/with a 240-minute
planned-maintenance (PM) window on LITHO starting at t=700. 4 rules, 5 seeds.

- **Maintenance hurts far more than noise.** At cv=0, the PM window raises average cycle time by 10-18% for every rule
  and cuts on-time delivery (EDD 51% to 31%, CR 32.5% to 12.5%, SPT 50% to 36%, FIFO 19% to 10%).
- **Noise barely moves averages here, and SPT even improves** (1467 to 1285 min at cv=0.5): with the same mean, noise
  creates more short operations for SPT to exploit. Caveat: the rules see each step's exact duration in advance. In a real
  fab the true time is unknown at dispatch, so this experiment understates the cost of variability.
- EDD has the lowest total tardiness in all six conditions. SPT has the widest spread of lot cycle times (std about 620-710 min vs about 400-580 for the others): it favours short lots and starves long ones.

![variability](results/variability.png)

## Run it
```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m fabopt.experiments all        # regenerates every CSV and PNG in results/ (~3 min)
pytest -q                               # 27 tests
streamlit run app/streamlit_app.py      # interactive dashboard
```
Individual experiments: `bench`, `minifab`, `whatif`, `hotlot`, `generated`, `opcurve`, `variability`.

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
One bottleneck tool; maintenance is a single planned window (no random breakdowns), and it starts only when
LITHO next frees up rather than interrupting a lot; rules know exact durations in advance; no batching tools
(furnaces); no setup times; no transport (AMHS) delays; 16 lots per scenario; CP-SAT time-limited to 20 s on the fab (best found,
not always proven optimal). The library's FCFS picks the operation earliest in its lot's route, which is not a
true arrival-time queue, so a separate FIFO rule is included.

## Future work
Hot-lot priority classes beyond one weight, AMHS transport delays between bays, batch tools, setup times,
tool-down events, reinforcement-learning dispatching (job_shop_lib ships gym environments), and a connection
to an MES/MCS-style event feed.

## Credits
[job_shop_lib](https://github.com/Pabloo22/job_shop_lib) (MIT licence).
