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

## Step 2 — Own CP-SAT model (`cpsat_model.py`)

**What I did:** wrote my own constraint-programming model with OR-Tools, because the library's solver can't handle *parallel tools* (a step that can run on any tool in a group) and only minimises makespan.

**The model in plain words**
- Each operation (one lot, one step) gets a **start time**, constrained to be ≥ the lot's release date.
- For each tool the step *could* use, an **optional interval** ("this op occupies this tool from start to end, if chosen"). Exactly one tool is chosen per step.
- **No-overlap** on every tool: a tool does one lot at a time.
- **Precedence**: a lot's next step can't start until the previous one ends.
- **Objective**: minimise either *makespan* (when everything is done) or *total weighted tardiness* (how late lots finish after their due dates, weighted by priority).

**Validation:** on ft06 it returns 55, the known optimum, matching the library solver. Tests also check that parallel tools are used, release dates are respected, and the urgent lot goes first when minimising tardiness.

**30-second explanation:** "A fab step can run on any tool in a group, and what matters is due dates, not just makespan. The library solver didn't do either, so I wrote my own CP-SAT model: interval variables, no-overlap per tool, precedence within a lot, and a tardiness objective. I checked it against a known optimum."

## Step 3 — Mini-fab model and KPIs (`minifab.py`, `rules.py`, `kpis.py`)

**The mini-fab** (a deliberately small stand-in for a real fab)
- Tool groups: DEP ×2, **LITHO ×1** (the intended bottleneck), ETCH ×2, CMP ×1, METRO ×1.
- Two products: A with 3 layers, B with 4. Each layer runs DEP → LITHO → ETCH → CMP → METRO, so every lot **returns to LITHO once per layer** (re-entrant flow, like real wafer processing).
- 16 lots arrive over 1400 minutes (release dates). Due date = release + a flow factor (1.5–2.5) × raw process time.
- Scenario choice: I first tried a 600-minute arrival window; it was so overloaded that three rules had 0% on-time lots, which tells you nothing. I widened it to 1400 *before* running CP-SAT, so it was not tuned to flatter any method.

**Rules** (a rule picks which waiting lot a free tool takes next)
- Library: SPT, FCFS, MWKR. Caveat: the library's FCFS picks the op earliest in its lot's route, so it is not a true arrival-time queue.
- Mine: **EDD** (earliest due date), **CR** (critical ratio = time left ÷ work left), **HOT** (hot lots first, ties by EDD).
- A custom tool chooser sends each lot to the tool in its group that frees up first. (The library default always picks the first tool and leaves the second idle.)

**KPIs:** makespan, cycle time (release → finish; average and P90), on-time %, total tardiness, utilization and idle time per tool, **bottleneck** (highest-utilization group), and WIP over time.

**30-second explanation:** "I built a small fab: parallel tool groups, lots that return to lithography once per layer, release dates and due dates. Then I measured what a fab engineer would: cycle time, on-time delivery, utilization, and which tool group is the bottleneck."

## Step 4 — Fab experiments (`experiments.py`, `results/`)

All seeded; 5 seeds unless noted. CP-SAT limited to 20 s per solve.

**A. Rule comparison** (`minifab_rules_mean.csv`)

| Rule | Avg cycle time | On-time % | Total tardiness |
|---|---|---|---|
| SPT | 1467 | 50.0 | 6629 |
| FCFS | 1906 | 10.0 | 10874 |
| MWKR | 2023 | 6.2 | 12686 |
| FIFO (true arrival order) | 1597 | 18.8 | 6534 |
| EDD | 1247 | 51.3 | 2491 |
| CR | 1403 | 32.5 | 2791 |
| CP-SAT (makespan) | 2025 | 10.0 | 12787 |
| CP-SAT (tardiness) | 1307 | 56.2 | 2312 |

What it shows:
1. **The objective decides the winner.** FCFS and MWKR, and CP-SAT told to minimise makespan, get ~6–10% on-time. (Numbers are from the final end-to-end run; CP-SAT rows drift slightly between runs because the solves are time-limited.) Rules that look at due dates (EDD, SPT) get 50%+.
2. **Makespan barely differs between methods** (3118–3328) because LITHO is the bottleneck. Everything waits on it, and no schedule can finish before LITHO does.
3. **EDD is within about 8% of CP-SAT on total tardiness** (2491 vs 2312), instantly and with no solver. That is the case for simple rules in a real fab.

**B. Bottleneck what-if** (`whatif_litho_mean.csv`): add a second LITHO tool under EDD.
- Makespan 3328 → 2369, average cycle time 1247 → 829, on-time 51% → 100%, total tardiness 2491 → 0.
- The bottleneck **moves from LITHO to CMP** (utilization drops from ~0.8 to 0.7). Fixing one bottleneck exposes the next.

**C. Hot lots** (`hotlot_mean.csv`): 2 high-priority lots (weight 5, tight due dates), 3 seeds.
- Hot-lot cycle time: FCFS 2252 → EDD 791 → HOT rule 774 → CP-SAT 754 minutes.
- The other lots' tardiness stays about the same (~225) under EDD, HOT and CP-SAT. Protecting hot lots did not cost the rest in this scenario.

**D. Generated instances with release and due dates** (`generated_release_due.csv`): 10 random 10-job × 5-machine instances.
- With release dates, CP-SAT's makespan advantage over the rules is smaller than on the plain benchmarks: SPT 8.4%, FCFS 4.7%, MWKR 6.7%, EDD 12.0%, CR 10.3%. When lots arrive over time, arrival times limit the makespan.
- On **total tardiness** the gap is large: CP-SAT averages 19 against 89–252 for the rules.

**Limitations to state in the interview:** one bottleneck tool, no tool breakdowns or PM windows, no batching tools (furnaces), no setup times, no transport (AMHS) delays, and a short horizon with 16 lots. CP-SAT is capped at 20 s, so it is "best found", not always proven optimal.

**30-second explanation:** "Rules that ignore due dates delivered 6–10% of lots on time, due-date-aware rules over 50%. Adding a second litho tool got on-time to 100% and moved the bottleneck to CMP. EDD gets within 8% of the solver on tardiness, which is why fabs use simple rules online."

## Step 5 — Dashboard, README, publish

- `app/streamlit_app.py`: pick a scenario (mini-fab or benchmark), a rule or CP-SAT, and see KPI tiles, the Gantt chart, utilization (bottleneck in red), WIP and an all-rules table. Sliders add LITHO tools or hot lots live. Tested headlessly in both modes with Streamlit's `AppTest`.
- `README.md`: every number comes from a committed CSV in `results/`, and the limitations are stated.
- `pytest -q` passes (27 tests).
- **To put the dashboard online (free):** at share.streamlit.io, connect the GitHub repo and set the main file to `app/streamlit_app.py`. `requirements.txt` is already there.

**30-second explanation:** "I wrapped it in a small dashboard so I can change the scenario live: add a litho tool, inject hot lots, switch rules, and see cycle time, on-time delivery and the bottleneck move."

## Step 6 — Phase 2: capacity planning and variability

**Why:** the real job posting asks for theory of constraints, capacity planning, flow optimization and "significantly reduce variability". Phase 1 had the bottleneck analysis, but no load sweep and no variability. This step closes both gaps.

**What I added**
1. **True FIFO rule.** The library's FCFS is not arrival order, so FIFO serves the lot that joined the queue first (end of its previous step, or its release date for the first step). It also finishes ahead of library FCFS: 18.8% vs 10.0% on-time.
2. **Operating curve.** Sweep the arrival rate from 50% to 120% of one LITHO tool's capacity and plot the X-factor (cycle time ÷ raw process time).
   - X-factor on 1 LITHO tool: 1.13 at 50% load → 1.94 at 100% (EDD); FIFO 1.15 → 2.44.
   - A second LITHO tool keeps it under 1.2 everywhere.
   - EDD's average cycle time at full load is 20% below FIFO's.
   - Why it matters: this is the classic factory-physics picture. A bottleneck tool near 100% load makes waiting time grow fast, and adding capacity at the bottleneck is worth far more than tuning rules. That is capacity planning in one chart.
   - Honest note: the rise is smoother than the textbook hockey stick, because 40 lots over a finite window never reach steady state.
3. **Variability experiment.** Process-time noise (same mean, coefficient of variation 0 / 0.25 / 0.5) × a 240-minute planned-maintenance window on LITHO, 4 rules.
   - **Maintenance hurts more than noise:** +10–19% average cycle time, and on-time delivery drops 8–28 points depending on rule and noise level.
   - **Noise barely matters here and SPT even gains** (more short jobs to exploit). Limitation: the rules know exact durations in advance, so this understates real variability.
   - EDD has the lowest total tardiness in all six conditions, though its on-time share falls the most under maintenance. SPT has the widest cycle-time spread, because it starves long lots.
4. **End-to-end run.** `python -m fabopt.experiments all` runs clean from scratch in about 3 minutes. Benchmark results reproduced exactly; the time-limited CP-SAT fab rows drifted slightly (e.g. CP-SAT-tardiness on-time 57.5% → 56.2%), so all docs were updated to the final run.

**How maintenance is modelled:** as an extra lot on LITHO with a release time, always dispatched first when waiting. It starts when LITHO next frees up after its start time; it does not interrupt a running lot. Its time counts as tool-busy but it is excluded from lot KPIs.

**30-second explanation:** "I swept load to build an operating curve: cycle time stays near raw process time up to about 70% of bottleneck capacity and then climbs. A second litho tool flattens it. Then I added noise and a litho maintenance window: maintenance was far more damaging than noise, and EDD kept the lowest tardiness throughout."
