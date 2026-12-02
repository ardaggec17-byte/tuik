"""Plain-text citation of the package and of the data it returned."""

from __future__ import annotations

import pandas as pd

from tuik._version import __version__

_RELEASE_YEAR = 2026
_REPO_URL = "https://github.com/ardaggec17-byte/tuik"


def _package_citation() -> str:
    return (
        f"Canpolat, A. E. ({_RELEASE_YEAR}). tuik: Unofficial Python client for TÜİK "
        f"population, migration and vital statistics data (Version {__version__}) [Computer software]. "
        f"{_REPO_URL}"
    )


def cite(df: pd.DataFrame | None = None) -> str:
    """Return a plain-text, APA-style citation.

    Without ``df`` the citation is for the ``tuik`` package. With a DataFrame
    returned by this package, a line crediting the data source (with its URL and
    retrieval date) is placed before the package citation.

    Raises ``ValueError`` if ``df.attrs`` has no ``"source"`` entry.
    """
    package = _package_citation()
    if df is None:
        return package
    attrs = df.attrs
    if "source" not in attrs:
        raise ValueError("df.attrs has no 'source'; pass a DataFrame returned by tuik")
    retrieved = str(attrs.get("retrieved_at", ""))[:10]
    version = attrs.get("tuik_version", __version__)
    line = f"{attrs['source']}. {attrs.get('source_url', '')}. Retrieved {retrieved}, via tuik {version}."
    return f"{line}\n\n{package}"
