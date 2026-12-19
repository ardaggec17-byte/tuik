# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.1] - 2026-12-19

### Changed
- The package description and the text of `tuik.cite()` no longer name only population, migration and vital statistics; the package covers much more.

## [1.0.0] - 2026-12-16

The names are now stable: code written for 1.0 keeps working in every 1.x version.

### Added
- A [documentation site](https://ardaggec17-byte.github.io/tuik/) in Turkish and English: first steps, examples to copy, every dataset and function, and answers to common questions.
- [What will not change](https://ardaggec17-byte.github.io/tuik/en/stability/): the names that stay from 1.0 on, and how anything is removed (a warning for at least 6 months, then a new major version).

### Changed
- **Breaking:** some names changed so that the same thing has the same name everywhere. They will stay as they are from 1.0 on.

  | Where | Before | Now |
  |---|---|---|
  | `provinces` | `code`, `name`, `name_upper` | `province_code`, `province`, `province_upper` |
  | `international_migration_by_country` | `citizenship` | `country` |
  | `age_dependency` | `male_0_14`, `female_0_14`, `share_0_14` (and the other age groups) | `age_0_14_male`, `age_0_14_female`, `age_0_14_pct` |
  | `sdmx_table()`, `sdmx_info()`, `quality()`, `revisions()` | `dataflow=` | `table=` |

  `tuik.provinces()` now merges with every province table. Before, a merge with `baby_names` matched province names to baby names and returned no rows.
- The README is much shorter; the details moved to the site.

### Removed
- **Breaking:** `tuik.datasets()` and `tuik.dataset()`, deprecated since 0.6.0. Use `tuik.search()` and `tuik.get()`; every table they downloaded is there.

## [0.9.0] - 2026-12-16

### Added
- `tuik.update_catalog()` downloads TÜİK's current list of SDMX tables and returns what is new, removed or updated; `search()` and `get()` use it from then on, without waiting for a new version of tuik.
- `tuik.quality("DF_…")` reports what is missing or inconsistent in a table: totals that differ from the sum of their parts, values published empty, skipped periods and series that stop early.
- `tuik.revisions("DF_…")` lists the values TÜİK revised, removed or filled in since your first copy. Every new download of a table is compared with the cached one, and `get()` warns when old values changed.
- `tuik.download([...], "folder")` saves many tables, one file each. Existing files are skipped, so the same call continues an interrupted one.

### Changed
- `DF_` tables are asked for in TÜİK's smaller structure-specific format: a 40 MB table is now a 12 MB download and took 23 seconds instead of about 73. The data is the same.
- `status` of a confidential value is now TÜİK's label for it ("Gizli veri"). These empty cells had no status or were marked as normal values, in 35 tables with detailed business or product data.
- The bundled list of SDMX tables is TÜİK's list of 16 December 2026: 587 tables instead of 539.

## [0.8.1] - 2026-12-16

### Fixed
- When TÜİK cannot be reached, a `filters=` or `start`/`end` request for an SDMX table now uses an older cached copy (of that selection or of the whole table) with a warning, as unfiltered requests already did. `tuik.sdmx_info()` does the same with its cached codes and labels.
- A whole-number float in `filters=` (`1.0`, as pandas reads a column of codes with a gap) is taken as the code `1`.
- `attrs["source_url"]` of a cached SDMX table is the address it was really downloaded from, including the filter and the years.

## [0.8.0] - 2026-12-14

### Added
- `tuik.sdmx_info("DF_…")` lists what an SDMX table holds before you download it: every breakdown with the codes the table actually uses, their Turkish and English labels, which ones are totals, and the years with data.
- `tuik.get("DF_…", filters={...})` downloads only the rows you ask for. Filter by column name (Turkish or English) or SDMX id, with codes or labels; a typo raises `ValueError` with suggestions before anything is downloaded.
- `tuik.get("DF_…", lang="en")` gives TÜİK's English labels and English column names.
- A progress line on stderr for long SDMX downloads; `progress=False` hides it.
- `start`/`end` are sent to TÜİK for SDMX tables, so only those years are downloaded.

## [0.7.1] - 2026-12-13

### Added
- SDMX tables are checked when downloaded: a `TuikDataWarning` names each total that differs from the sum of its parts (allowing for rounding and subtracting contra accounts marked "(-)"). Only series whose parts add up in most periods are judged, so index, rate and share tables that are not sums stay silent. Of the 529 tables with data, three show such differences in TÜİK's own figures.

### Fixed
- `tuik.get()` failed on `DF_UHTI_COGRAFI_C`, `DF_UHTI_HIZMET_COGRAFI_C`, `DF_UHTI_HIZMET_EKONOMIK_C` and `DF_UHTI_HIZMET_TURU_C`, where TÜİK sends some periods twice (a confidential observation without a value next to the published one). The published value is kept.

## [0.7.0] - 2026-12-13

### Added
- `tuik.get("DF_…")` and `tuik.sdmx_table(id)`: any of the 539 tables of TÜİK's SDMX service as a tidy long table (`period`, `date`, a Turkish label and a `_code` column per breakdown, `is_total`, `value`, `status`), with `start`/`end`/`save`/`refresh` like every dataset. Needs `TUIK_API_KEY`; cached for 7 days as compressed CSV; nothing is bundled or hosted.
- `is_total` marks rows that are totals of other rows (`_T` codes, parent codes whose children are present, Türkiye next to its regions), so `df[~df["is_total"]]` keeps only the most detailed rows.
- `tuik.search()` also lists matching SDMX tables after the catalog datasets, and the empty search lists the SDMX topics with their table counts; `as_frame=True` gains a `source` column (`"catalog"` or `"sdmx"`).
- `scripts/build_sdmx_catalog.py` rebuilds the bundled SDMX table list (`sdmx_catalog.csv`, metadata only).

### Changed
- The missing-key message names the SDMX tables too, and key-related messages link to the README's "API key" section.

## [0.6.0] - 2026-12-13

### Added
- `tuik.search(text)`: searches the catalog in Turkish or English (case and Turkish letters ignored, typos redirected to the closest word) and prints a ready-to-run line of code for each match. `tuik.search()` lists every dataset by topic; `as_frame=True` returns a table instead of printing.
- `tuik.get(id, **kwargs)`: downloads any catalog dataset by the id that `search()` shows, with the same arguments as the dataset's own function. Unknown ids raise `ValueError` with suggestions; nothing is guessed.
- Every data function takes keyword-only `start` and `end` (a year, or `"YYYY-MM"` for monthly data; both ends included), `save` (`.csv`, `.xlsx`, `.dta`, `.sav`, `.parquet`) and `csv_format` (`"excel"`: `;` and decimal comma, the default; or `"international"`). Arguments are validated before anything is downloaded. `.xlsx` files get a `Kaynak` sheet with the TÜİK source, retrieval date and citation.
- Optional extras for the new formats: `tuik[excel]`, `tuik[spss]`, `tuik[parquet]`.
- Eleven more population-portal tables, reached with `tuik.get()` (`education` also as `tuik.education()`): `education`, `place_of_birth`, `citizenship`, `foreign_born_population`, `international_migration_by_country`, `migration_reasons_by_education`, `migration_reasons_by_age`, `household_size`, `dwellings`, `dwelling_facilities` and `buildings` (2021 survey tables). Each has its own checks (parts against totals, provinces against Türkiye, percentages in 0–100).
- README "Quick start" and a "Datasets" table generated from the catalog (EN and TR), plus notes for Spyder and Jupyter users.

### Changed
- All messages (errors, warnings, `search()` output and the save messages) are in English. `search()` shows dataset titles in English and Turkish.
- `start`/`end` also accept a year as text (`"2020"`) and, for monthly data, a date (`datetime.date`, `datetime.datetime` or `pd.Timestamp`, e.g. `df["date"].max()`).
- `search()` ranks results that match rarer words first ("yaşlı nüfus" finds `age_dependency`), knows more synonyms (mülteci, Suriyeli, çalışan, işsiz, fiyat artışı, refugees), and corrects a typo only to a word with the same first letter.
- Response errors explain what to do (try later, `pip install -U tuik`, then open an issue); an SDMX HTTP 404 says the dataflow or version may not exist or have no data.

### Deprecated
- `datasets()` and `dataset()` emit a `FutureWarning` and will be removed in a future version; use `tuik.search()` and `tuik.get()`.

### Fixed
- When TÜİK's token service keeps answering HTTP 5xx, the error now suggests checking `TUIK_API_KEY`: TÜİK answers an invalid or expired key with HTTP 500 rather than 401.
- Saving a table whose rows are named by its index (the `migration(format="matrix")` origin rows) writes that index as the first column instead of dropping it.
- If the file cannot be written (for example it is open in Excel), a warning is shown and the downloaded table is still returned.
- `search()` finds everyday phrasings: suffixes ("nüfusu"), filler words ("il", "verileri", "by") and province names no longer make a query come back empty, a misspelling is corrected word by word, and a province name adds a `province=` hint.
- A token response without `access_token` is retried like other temporary failures instead of failing at once.
- The SDMX client takes the dataflow version (`version=`, default `"1.0"`); some TÜİK dataflows are at 1.1 or 1.2 and returned HTTP 404 with a fixed 1.0. `inflation()` and `unemployment()` were not affected.

## [0.5.0] - 2026-12-06

### Added
- `inflation()`: monthly consumer price index (2025=100) and its monthly, year-to-date, annual and twelve-month-average changes, from January 2005.
- `unemployment()`: monthly unemployment, employment and participation rates (also seasonally adjusted) and labour force, employed and unemployed counts (age 15+), from January 2005.
- Both use TÜİK's official SDMX web service with the user's own free API key in `TUIK_API_KEY`. The key is never stored or shown; requests to the service are at least 12.5 s apart. `TuikAuthError` explains how to get a key. Every other function still works without one.
- Checks: missing months, rates against the index, labour force against employed + unemployed, and the unemployment rate against the counts (`TuikDataWarning`; data is never altered).
- README section "Inflation and unemployment" (EN and TR).

## [0.4.0] - 2026-12-03

### Added
- `province_shapes()`: boundaries of the 81 provinces as a geopandas `GeoDataFrame` (EPSG:4326) with `province_code`, `province`, `nuts1`, `nuts2`, `nuts3` and `geometry`, ready to merge with any province-level table. The boundary file is downloaded from the TÜİK geographic statistics portal on first use and cached like the other data; it is not bundled.
- Optional `geo` extra: `pip install "tuik[geo]"` installs geopandas and matplotlib. `import tuik` still works without them.
- README "Maps" section (EN and TR) and `examples/net_migration_map.py` with its figure.

## [0.3.0] - 2026-12-03

### Added
- `baby_names()`, `common_names()` and `common_surnames()`: TÜİK's name statistics (top 30 ranks per place, year and sex, ties included) for Türkiye and provinces from 2018, with `sex`, `province` and `year` filters. Names are given in Turkish title case, with TÜİK's upper-case spelling kept in `name_upper` / `surname_upper`.
- `tuik.datasets()` lists the three name datasets with their functions.
- README "Names" section (EN and TR).

### Changed
- The province totals = Türkiye check uses the Türkiye table only when it is already cached and fresh; it never triggers an extra download, and it is skipped when the Türkiye table is missing or stale.
- New province totals = Türkiye checks for `migration_summary()` (inflow, outflow), `international_migration()` (all six columns), `migration_reasons()` (each direction and reason) and `marital_status()` (each status and sex).
- When sources of one call come from an expired cache, a single warning is emitted that lists each source (with its retrieval date) instead of one warning per source.
- Every request to TÜİK (page visits, data pages, year lists and retries) now starts at least 1 s after the previous one completed; retries wait for the longer of their backoff and this gap. `NipClient` takes `min_interval` (default 1.0), with `page_delay` kept as an alias.
- The `dataset()` docstring documents the column dtypes (nullable `Int64`/`Float64`, or string).

## [0.2.0] - 2026-12-02

### Added
- Twelve topic functions: `births()`, `deaths()`, `marriages()`, `divorces()`, `migration_summary()`, `international_migration()`, `migration_reasons()`, `population_indicators()`, `age_dependency()`, `households()`, `marital_status()` and `foreign_population()`.
- `tuik.datasets()` (catalog of the 50 portal datasets) and `tuik.dataset()` (any of the 27 supported datasets with TÜİK's original Turkish column headers).
- Province aliases: Afyon, Antep, Urfa, Maraş, K.Maraş, İçel and Elaziz.
- Parsing of decimal and negative numbers in TÜİK tables.
- README sections for the new functions and for saving results (EN and TR).

### Changed
- HTTP 403 and 429 responses now raise `TuikConnectionError` (instead of `TuikResponseError`), so an expired cache is returned with a warning when one exists.

## [0.1.0] - 2026-12-02

### Added
- `tuik.migration()`: province-to-province internal migration (long and matrix formats).
- `tuik.population()`: total, male and female population for Türkiye and provinces, with historical provinces.
- `tuik.population_by_age()`: Türkiye population by age group.
- `tuik.provinces()`: reference list of the 81 provinces with NUTS codes.
- On-disk cache (7 days) with `refresh=True`, `tuik.clear_cache()`, `TUIK_CACHE_DIR` and `TUIK_PROGRESS`.
- `tuik.cite()` and provenance in `df.attrs`.
- `TuikDataWarning` for numeric inconsistencies in the source data, and `TuikError` subclasses for connection, response-format and province-lookup problems.
