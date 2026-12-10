"""Fab KPIs computed from a Schedule on a mini-fab instance."""
from __future__ import annotations

import numpy as np
import pandas as pd
from job_shop_lib import Schedule

from .minifab import tool_names


def lot_table(schedule: Schedule) -> pd.DataFrame:
    """One row per lot: release, finish, cycle time, due date, tardiness, weight."""
    inst = schedule.instance
    finish: dict[int, int] = {}
    for machine_ops in schedule.schedule:
        for s in machine_ops:
            finish[s.job_id] = max(finish.get(s.job_id, 0), s.end_time)
    rows = []
    for lot in inst.metadata["lots"]:
        j = lot["lot"]
        rows.append({
            **lot,
            "finish": finish[j],
            "cycle_time": finish[j] - lot["release"],
            "tardiness": max(0, finish[j] - lot["due"]),
        })
    df = pd.DataFrame(rows)
    df["x_factor"] = (df["cycle_time"] / df["raw_time"]).round(2)  # cycle time / raw process time
    return df


def tool_table(schedule: Schedule) -> pd.DataFrame:
    """One row per tool: busy time, utilization (busy / makespan), idle time, group."""
    inst = schedule.instance
    names = tool_names(inst.metadata["tools"])
    makespan = schedule.makespan()
    rows = []
    for m, ops in enumerate(schedule.schedule):
        busy = sum(s.end_time - s.start_time for s in ops)
        rows.append({
            "tool": names[m], "group": names[m].split("-")[0], "busy": busy,
            "utilization": round(busy / makespan, 3), "idle": makespan - busy,
        })
    return pd.DataFrame(rows)


def group_utilization(tools: pd.DataFrame) -> pd.DataFrame:
    g = tools.groupby("group", sort=False).agg(utilization=("utilization", "mean"), idle=("idle", "sum"), n_tools=("tool", "count"))
    return g.sort_values("utilization", ascending=False)


def bottleneck(tools: pd.DataFrame) -> str:
    """The tool group with the highest average utilization."""
    return group_utilization(tools).index[0]


def wip_curve(schedule: Schedule) -> pd.DataFrame:
    """Work in progress over time: lots released but not yet finished."""
    lots = lot_table(schedule)
    times = np.unique(np.concatenate([lots["release"], lots["finish"]]))
    wip = [int(((lots["release"] <= t) & (lots["finish"] > t)).sum()) for t in times]
    return pd.DataFrame({"time": times, "wip": wip})


def summary(schedule: Schedule) -> dict:
    lots, tools = lot_table(schedule), tool_table(schedule)
    w = lots["weight"]
    return {
        "makespan": schedule.makespan(),
        "avg_cycle_time": round(float(lots["cycle_time"].mean()), 1),
        "p90_cycle_time": round(float(lots["cycle_time"].quantile(0.9)), 1),
        "on_time_pct": round(float((lots["tardiness"] == 0).mean() * 100), 1),
        "total_tardiness": int(lots["tardiness"].sum()),
        "weighted_tardiness": int((lots["tardiness"] * w).sum()),
        "bottleneck": bottleneck(tools),
        "bottleneck_util": round(float(group_utilization(tools).iloc[0]["utilization"]), 3),
    }
