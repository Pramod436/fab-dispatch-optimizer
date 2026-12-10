"""Interactive demo: pick a scenario and a dispatching rule, see KPIs, Gantt chart and bottleneck."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd
import streamlit as st
from job_shop_lib.visualization.gantt import plot_gantt_chart

from fabopt import benchmarks as bm
from fabopt import kpis, plots
from fabopt.cpsat_model import solve_cpsat
from fabopt.minifab import FabConfig, generate_fab
from fabopt.rules import FAB_RULES, run_fab_rule

st.set_page_config(page_title="Fab Dispatch Optimizer", layout="wide")
st.title("Fab Dispatching & Scheduling Optimizer")
st.caption("Dispatching rules vs OR-Tools CP-SAT. Built on job_shop_lib.")

mode = st.sidebar.radio("Scenario", ["Mini-fab", "Benchmark job shop"])


@st.cache_data(show_spinner="Solving...")
def fab_schedule(seed: int, litho: int, hot: int, cv: float, pm: bool, method: str, limit: int):
    cfg = FabConfig(seed=seed, hot_lots=hot, duration_cv=cv, litho_pm=(700, 240) if pm else None,
                    tools={"DEP": 2, "LITHO": litho, "ETCH": 2, "CMP": 1, "METRO": 1})
    inst = generate_fab(cfg)
    if method.startswith("CP-SAT"):
        objective = "makespan" if "makespan" in method else "tardiness"
        weights = [lot["weight"] for lot in inst.metadata["lots"]]
        weights += [1000] * (inst.num_jobs - len(weights))  # maintenance job: treat its window as fixed
        return solve_cpsat(inst, objective, limit, weights=weights)
    return run_fab_rule(inst, method)


if mode == "Mini-fab":
    seed = st.sidebar.number_input("Random seed", 0, 99, 1)
    litho = st.sidebar.slider("LITHO tools (the bottleneck)", 1, 3, 1)
    hot = st.sidebar.slider("Hot lots (5x priority, tight due date)", 0, 4, 0)
    cv = st.sidebar.select_slider("Process-time variability (cv)", [0.0, 0.25, 0.5], value=0.0)
    pm = st.sidebar.checkbox("LITHO maintenance window (240 min at t=700)")
    methods = FAB_RULES + ["CP-SAT (makespan)", "CP-SAT (tardiness)"]
    method = st.sidebar.selectbox("Dispatching rule / solver", methods, index=methods.index("EDD"))
    limit = st.sidebar.slider("CP-SAT time limit (s)", 2, 20, 8)

    schedule = fab_schedule(seed, litho, hot, cv, pm, method, limit)
    k = kpis.summary(schedule)
    cols = st.columns(5)
    cols[0].metric("Makespan (min)", k["makespan"])
    cols[1].metric("Avg cycle time (min)", k["avg_cycle_time"])
    cols[2].metric("On-time lots", f'{k["on_time_pct"]}%')
    cols[3].metric("Total tardiness (min)", k["total_tardiness"])
    cols[4].metric("Bottleneck", k["bottleneck"], f'{k["bottleneck_util"] * 100:.0f}% busy')

    st.pyplot(plots.plot_fab_gantt(schedule, f"Mini-fab - {method}"))
    left, right = st.columns(2)
    left.pyplot(plots.plot_utilization(schedule, "Tool utilization (red = bottleneck group)"))
    right.pyplot(plots.plot_wip(schedule, "Work in progress over time"))

    st.subheader("All rules on this scenario")
    rows = [{"rule": r, **kpis.summary(fab_schedule(seed, litho, hot, cv, pm, r, limit))} for r in methods]
    st.dataframe(pd.DataFrame(rows).set_index("rule"), width="stretch")
    with st.expander("Lots"):
        st.dataframe(kpis.lot_table(schedule), width="stretch")
else:
    name = st.sidebar.selectbox("Benchmark instance", bm.INSTANCES)
    rule = st.sidebar.selectbox("Dispatching rule", list(bm.RULES))
    limit = st.sidebar.slider("CP-SAT time limit (s)", 2, 30, 10)
    inst = bm.load_benchmark_instance(name)
    rule_sched = bm.run_rule(inst, bm.RULES[rule])
    cpsat, _ = bm.run_cpsat(inst, limit)
    opt = inst.metadata.get("optimum")
    cols = st.columns(4)
    cols[0].metric(f"{rule} makespan", rule_sched.makespan())
    cols[1].metric("CP-SAT makespan", cpsat.makespan())
    cols[2].metric("Known optimum", opt)
    cols[3].metric("CP-SAT reduction", f"{(rule_sched.makespan() - cpsat.makespan()) / rule_sched.makespan() * 100:.1f}%")
    for title, s in ((f"{name} - {rule}", rule_sched), (f"{name} - CP-SAT", cpsat)):
        fig, _ = plot_gantt_chart(s, title=title)
        fig.set_size_inches(11, 4)
        st.pyplot(fig)
    st.subheader("Saved results: 10 benchmarks")
    st.dataframe(pd.read_csv(Path(__file__).resolve().parents[1] / "results" / "benchmark.csv"), width="stretch")
