"""Unofficial Python client for TÜİK (Turkish Statistical Institute) data."""

from typing import TYPE_CHECKING

from tuik import _cache
from tuik._sdmx_catalog import update_catalog
from tuik._version import __version__
from tuik.bulk import download
from tuik.cite import cite
from tuik.demography import (
    age_dependency,
    foreign_population,
    households,
    marital_status,
    population_indicators,
)
from tuik.economy import inflation, unemployment
from tuik.education import education
from tuik.errors import (
    ProvinceNotFoundError,
    TuikAuthError,
    TuikConnectionError,
    TuikDataWarning,
    TuikError,
    TuikResponseError,
)
from tuik.geo import province_shapes
from tuik.migration import migration
from tuik.migration_stats import international_migration, migration_reasons, migration_summary
from tuik.names import baby_names, common_names, common_surnames
from tuik.population import population, population_by_age
from tuik.provinces import provinces
from tuik.quality import quality
from tuik.registry import get
from tuik.revisions import revisions
from tuik.sdmx_tables import sdmx_info, sdmx_table
from tuik.search import search
from tuik.vital import births, deaths, divorces, marriages


def clear_cache() -> None:
    """Delete all cached TÜİK downloads."""
    _cache.clear()


__all__ = [  # noqa: RUF022 - order is part of the documented public API
    "migration",
    "population",
    "population_by_age",
    "provinces",
    "cite",
    "clear_cache",
    "__version__",
    "TuikError",
    "TuikConnectionError",
    "TuikResponseError",
    "ProvinceNotFoundError",
    "TuikDataWarning",
    "births",
    "deaths",
    "marriages",
    "divorces",
    "migration_summary",
    "international_migration",
    "migration_reasons",
    "population_indicators",
    "age_dependency",
    "households",
    "marital_status",
    "foreign_population",
    "baby_names",
    "common_names",
    "common_surnames",
    "province_shapes",
    "inflation",
    "unemployment",
    "TuikAuthError",
    "get",
    "search",
    "education",
    "sdmx_table",
    "sdmx_info",
    "update_catalog",
    "quality",
    "revisions",
    "download",
]

if not TYPE_CHECKING:  # a type checker would accept any name if it saw this

    def __getattr__(name: str) -> object:
        if name in ("datasets", "dataset"):
            raise AttributeError(
                f"tuik.{name}() was removed in 1.0: "
                "find datasets with tuik.search() and download them with tuik.get(id)"
            )
        raise AttributeError(f"module 'tuik' has no attribute {name!r}")
