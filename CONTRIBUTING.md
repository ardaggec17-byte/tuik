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
