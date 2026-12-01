# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - unreleased

### Added
- `tuik.migration()`: province-to-province internal migration (long and matrix formats).
- `tuik.population()`: total, male and female population for Türkiye and provinces, with historical provinces.
- `tuik.population_by_age()`: Türkiye population by age group.
- `tuik.provinces()`: reference list of the 81 provinces with NUTS codes.
- On-disk cache (7 days) with `refresh=True`, `tuik.clear_cache()`, `TUIK_CACHE_DIR` and `TUIK_PROGRESS`.
- `tuik.cite()` and provenance in `df.attrs`.
- `TuikDataWarning` for numeric inconsistencies in the source data, and `TuikError` subclasses for connection, response-format and province-lookup problems.
