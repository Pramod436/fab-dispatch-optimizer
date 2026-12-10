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
