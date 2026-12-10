"""Figures: rule comparison bars and Gantt charts."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from job_shop_lib import Schedule
from job_shop_lib.visualization.gantt import plot_gantt_chart


def plot_makespan_bars(df: pd.DataFrame, path: str) -> None:
    """Grouped bars of makespan per instance, normalised to the known optimum (1.00 = optimal)."""
    cols = ["SPT", "MWKR", "FCFS", "CP-SAT"]
    ratio = df[cols].div(df["optimum"], axis=0)
    x = np.arange(len(df))
    width = 0.2
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for i, c in enumerate(cols):
        ax.bar(x + (i - 1.5) * width, ratio[c], width, label=c)
    ax.axhline(1.0, color="black", lw=0.8, ls="--")
    ax.set_xticks(x, df["instance"])
    ax.set_ylabel("Makespan / known optimum")
    ax.set_title("Dispatching rules vs CP-SAT on 10 job shop benchmarks")
    ax.legend(ncol=4)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_schedule_gantt(schedule: Schedule, title: str, path: str) -> None:
    fig, _ = plot_gantt_chart(schedule, title=title)
    fig.set_size_inches(11, 4.5)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
