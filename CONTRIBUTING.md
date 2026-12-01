# Contributing

## Setup

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows; on Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
```

## Checks

```bash
pytest                 # offline tests (fixtures, no network)
pytest -m live         # hits the real TÜİK servers; run sparingly
ruff check . && ruff format --check .
mypy
```

## Reporting a TÜİK format change

TÜİK's endpoints are undocumented and can change without notice. If you see a
`TuikResponseError`, or a `TuikDataWarning` that is not already a known exception,
please open an issue with the full error message, the function call you made and
the package version (`tuik.__version__`).
