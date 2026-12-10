# fab-dispatch-optimizer

Dispatching rules vs OR-Tools CP-SAT for job shop scheduling, with a mini semiconductor-fab model
(work in progress). Built on [job_shop_lib](https://github.com/Pabloo22/job_shop_lib) (MIT).

## Quick start
```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m fabopt.experiments bench   # writes results/benchmark.csv and figures
pytest -q
```

See [docs/BUILD_LOG.md](docs/BUILD_LOG.md) for a step-by-step account of what was built and why.
