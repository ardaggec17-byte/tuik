"""Unofficial Python client for TÜİK (Turkish Statistical Institute) data."""

from tuik._version import __version__
from tuik.migration import migration
from tuik.population import population, population_by_age
from tuik.provinces import provinces

__all__ = ["__version__", "migration", "population", "population_by_age", "provinces"]
