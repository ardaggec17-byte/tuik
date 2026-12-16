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
pytest --cov           # the same, with test coverage; CI wants at least 95%
pytest -m live         # hits the real TÜİK servers; run sparingly
ruff check . && ruff format --check .
mypy
```

## Names are a promise

Since 1.0, published names stay: see [What will not change](https://ardaggec17-byte.github.io/tuik/en/stability/).
`tests/api_contract.json` lists them and `tests/test_contract.py` compares. If you add a
function, an argument or a dataset, add it to the file. Do not rename or remove a line
before a new major version; deprecate it with a `FutureWarning` instead.

## Reporting a TÜİK format change

TÜİK's endpoints are undocumented and can change without notice. If you see a
`TuikResponseError`, or a `TuikDataWarning` that is not already a known exception,
please open an issue with the full error message, the function call you made and
the package version (`tuik.__version__`).

## Releasing

Releases are published to PyPI by `.github/workflows/release.yml` using Trusted Publishing
(no API token). One-time setup on PyPI (Publishing > Add a trusted publisher):

- Owner: `ardaggec17-byte`
- Repository: `tuik`
- Workflow: `release.yml`
- Environment: `pypi`

To release:

1. Bump the version in `src/tuik/_version.py`.
2. Update `CHANGELOG.md`, and in `CITATION.cff` bump `version:` to the same number and
   add or update `date-released:` (YYYY-MM-DD).
3. Commit, then tag: `git tag vX.Y.Z`.
4. Push the commit and the tag: `git push && git push origin vX.Y.Z`.

The release workflow runs the offline tests and refuses to build if the tag (without the
leading `v`) differs from `tuik.__version__`.
