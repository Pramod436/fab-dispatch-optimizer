"""Mini semiconductor-fab generator.

Tool groups (a step can run on any tool in its group):
  DEP x2, LITHO x1 (intentional bottleneck), ETCH x2, CMP x1, METRO x1
Every layer of a lot runs DEP -> LITHO -> ETCH -> CMP -> METRO, so lots return to the same
tool groups once per layer (re-entrant flow, like a real fab).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from job_shop_lib import JobShopInstance, Operation

# step -> (base duration range in minutes)
STEP_TIMES = {"DEP": (30, 50), "LITHO": (40, 60), "ETCH": (30, 50), "CMP": (20, 40), "METRO": (10, 20)}
LAYER_FLOW = ["DEP", "LITHO", "ETCH", "CMP", "METRO"]
PRODUCT_LAYERS = {"A": 3, "B": 4}


@dataclass
class FabConfig:
    tools: dict[str, int] = field(default_factory=lambda: {"DEP": 2, "LITHO": 1, "ETCH": 2, "CMP": 1, "METRO": 1})
    n_lots: int = 16
    release_spread: int = 1400  # lots arrive uniformly in [0, release_spread]
    flow_factor: tuple[float, float] = (1.5, 2.5)  # due date = release + FF * raw process time
    hot_lots: int = 0
    hot_flow_factor: float = 1.2
    hot_weight: int = 5
    seed: int = 0


def tool_ids(tools: dict[str, int]) -> dict[str, list[int]]:
    """Assign consecutive machine ids to each tool, grouped by tool group."""
    ids, nxt = {}, 0
    for group, n in tools.items():
        ids[group] = list(range(nxt, nxt + n))
        nxt += n
    return ids


def tool_names(tools: dict[str, int]) -> dict[int, str]:
    """machine id -> readable name, e.g. 3 -> 'ETCH-1'."""
    return {m: f"{g}-{i + 1}" for g, ms in tool_ids(tools).items() for i, m in enumerate(ms)}


def generate_fab(cfg: FabConfig = FabConfig()) -> JobShopInstance:
    """Build a seeded instance. metadata keeps lot info (product, weight, hot) for the KPIs."""
    rng = random.Random(cfg.seed)
    ids = tool_ids(cfg.tools)
    hot = set(rng.sample(range(cfg.n_lots), cfg.hot_lots)) if cfg.hot_lots else set()
    jobs, lots = [], []
    for lot in range(cfg.n_lots):
        product = rng.choice(list(PRODUCT_LAYERS))
        release = rng.randint(0, cfg.release_spread)
        durations = [
            rng.randint(*STEP_TIMES[step])
            for _ in range(PRODUCT_LAYERS[product])
            for step in LAYER_FLOW
        ]
        steps = LAYER_FLOW * PRODUCT_LAYERS[product]
        ff = cfg.hot_flow_factor if lot in hot else rng.uniform(*cfg.flow_factor)
        due = release + round(ff * sum(durations))
        ops = [
            Operation(
                ids[step], d,
                release_date=release if k == 0 else 0,
                due_date=due if k == len(steps) - 1 else None,
            )
            for k, (step, d) in enumerate(zip(steps, durations))
        ]
        jobs.append(ops)
        lots.append({
            "lot": lot, "product": product, "release": release, "due": due,
            "weight": cfg.hot_weight if lot in hot else 1, "hot": lot in hot,
            "raw_time": sum(durations),
        })
    return JobShopInstance(jobs, name=f"minifab_seed{cfg.seed}", lots=lots, tools=cfg.tools)
