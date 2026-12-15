# tuik

[Türkçe](https://github.com/ardaggec17-byte/tuik/blob/main/README.tr.md) | English

Turkish official statistics as tidy pandas tables, in one line of Python. `tuik` downloads population, migration, births, deaths, marriages, names, education, housing, inflation and unemployment data from TÜİK (Turkish Statistical Institute), plus any of the nearly 600 tables of its SDMX service, checks it, and returns a clean `DataFrame` with English column names, ready to analyse or save to Excel, Stata or SPSS.

```python
import tuik

tuik.search("nüfus")  # find a dataset
df = tuik.get("population", province="all", start=2020)  # download it
```

**Contents:** [Install](#install) · [Quick start](#quick-start) · [Datasets](#datasets) · [Options](#options-for-every-dataset) · [Datasets by topic](#datasets-by-topic) · [SDMX tables](#sdmx-tables) · [API key](#api-key) · [Tips](#tips) · [Citing](#citing)

> This is an unofficial project. It is not affiliated with, endorsed by, or connected to TÜİK.

[![PyPI](https://img.shields.io/pypi/v/tuik)](https://pypi.org/project/tuik/)
[![Python versions](https://img.shields.io/pypi/pyversions/tuik)](https://pypi.org/project/tuik/)
[![CI](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml)
[![Live service check](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml)

![Net internal migration rate by province](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

## Install

```bash
pip install tuik
```

Python 3.10 or newer. No TÜİK statistics are bundled: data is downloaded from TÜİK the first time you ask for it and cached on your computer.

Optional extras, only for the features that need them:

| Extra | Install | Needed for |
|---|---|---|
| `excel` | `pip install "tuik[excel]"` | `save="file.xlsx"` |
| `spss` | `pip install "tuik[spss]"` | `save="file.sav"` (`.csv` and `.dta` need nothing extra) |
| `parquet` | `pip install "tuik[parquet]"` | `save="file.parquet"` |
| `geo` | `pip install "tuik[geo]"` | `tuik.province_shapes()` (maps) |

## Quick start

Three steps: find a dataset, download it, save it.

**1. Find it.** Search in Turkish or English; case and Turkish letters do not matter ("egitim" finds "eğitim"):

```python
import tuik

tuik.search("eğitim")
```

```text
2 results:

1. Educational attainment / Eğitim durumu (6 ve üstü yaş) (annual, Türkiye and provinces), 2008 – 2025
   tuik.get("education", start=2021, end=2025)

2. Reasons for migration by education / Eğitim durumuna göre göç etme nedenleri (annual, Türkiye), 2018 – 2024
   tuik.get("migration_reasons_by_education", start=2020, end=2024)
```

Every result ends with a line of code you can copy. `tuik.search()` with no text lists every dataset by topic.

**2. Download it.** `tuik.get()` takes the id from the search result:

```python
df = tuik.get("education", start=2020, end=2024)
```

| year | level | province | education | total | male | female | male_pct | female_pct |
|---|---|---|---|---|---|---|---|---|
| 2020 | country | Türkiye | total | 74910574 | 37472720 | 37437854 | | |
| 2020 | country | Türkiye | illiterate | 1914783 | 262501 | 1652282 | 0.7 | 4.5 |
| 2020 | country | Türkiye | literate_no_school | 7638845 | 3251226 | 4387619 | 8.8 | 11.8 |
| … | | | | | | | | |

One row per year and category, English column names, numbers as numbers. Add `province="all"` for every province.

**3. Save it.** Add `save=` to any call; the file type follows the extension:

```python
df = tuik.get("education", start=2020, end=2024, save="education.xlsx")
```

```text
Saved: C:\Users\you\education.xlsx
```

The table is still returned. The Excel file gets a second sheet, `Kaynak`, with the TÜİK source, the download date and a citation; for other formats the source is printed under the path.

## Datasets

Every dataset below works with `tuik.get("<id>")`. The table is generated from the package's catalog.

<!-- catalog:start -->
| id | Data | Frequency | Levels | Years |
|---|---|---|---|---|
| `population` | Population by sex | annual | Türkiye, provinces | 1927 – 2025 |
| `population_by_age` | Population by age group | annual | Türkiye | 1935 – 2025 |
| `population_indicators` | Population growth, density and median age | annual | Türkiye, provinces | 1935 – 2025 |
| `age_dependency` | Age dependency ratio | annual | Türkiye, provinces | 1935 – 2025 |
| `marital_status` | Marital status | annual | Türkiye, provinces | 1935 – 2025 |
| `households` | Households | annual | Türkiye, provinces | 2008 – 2025 |
| `foreign_population` | Foreign population | annual | Türkiye, provinces | 2008 – 2025 |
| `births` | Births and fertility | annual | Türkiye, provinces | 2009 – 2025 |
| `deaths` | Deaths and infant mortality | annual | Türkiye, provinces | 2009 – 2025 |
| `marriages` | Marriages | annual | Türkiye, provinces | 2010 – 2025 |
| `divorces` | Divorces | annual | Türkiye, provinces | 2001 – 2025 |
| `migration` | Migration between provinces (origin–destination) | annual | provinces | 2008 – 2025 |
| `migration_summary` | Migration summary by province (in, out, net) | annual | Türkiye, provinces | 2008 – 2025 |
| `migration_reasons` | Reasons for migration | annual | Türkiye, provinces | 2018 – 2025 |
| `international_migration` | International migration by province | annual | Türkiye, provinces | 2016 – 2024 |
| `baby_names` | Most common baby names | annual | Türkiye, provinces | 2018 – 2025 |
| `common_names` | Most common names | annual | Türkiye, provinces | 2018 – 2025 |
| `common_surnames` | Most common surnames | annual | Türkiye, provinces | 2018 – 2025 |
| `inflation` | Monthly inflation (CPI) | monthly | Türkiye | 2005-01 – 2026-11 |
| `unemployment` | Monthly unemployment and employment | monthly | Türkiye | 2005-01 – 2026-10 |
| `education` | Educational attainment | annual | Türkiye, provinces | 2008 – 2025 |
| `place_of_birth` | Population by place of birth | annual | Türkiye, provinces | 2014 – 2025 |
| `citizenship` | Foreign population by citizenship | annual | Türkiye, provinces | 2012 – 2025 |
| `foreign_born_population` | Foreign-born population | annual | Türkiye | 2014 – 2025 |
| `international_migration_by_country` | International migration by country of citizenship | annual | Türkiye | 2016 – 2024 |
| `migration_reasons_by_education` | Reasons for migration by education | annual | Türkiye | 2018 – 2024 |
| `migration_reasons_by_age` | Reasons for migration by age group | annual | Türkiye | 2018 – 2024 |
| `household_size` | Households by size | annual | Türkiye, provinces | 2012 – 2025 |
| `dwellings` | Dwellings: tenure, rooms, heating, fuel | annual | Türkiye, provinces | 2021 |
| `dwelling_facilities` | Dwelling facilities: piped water, toilet, bathroom | annual | Türkiye, provinces | 2021 |
| `buildings` | Buildings: construction year, floors | annual | Türkiye, provinces | 2021 |
<!-- catalog:end -->

## Options for every dataset

Every dataset accepts the same few arguments, whether you call `tuik.get("<id>", ...)` or the function directly (`tuik.population(...)`).

| Argument | What it does | Example |
|---|---|---|
| `start`, `end` | Keep rows between two dates, both ends included. A year (`2015` or `"2015"`) for annual data; for monthly data also a month (`"2024-07"`) or a date (`df["date"].max()`, `datetime.date.today()`). | `start=2015, end=2024` |
| `province` | Datasets with a province level. Without it you get Türkiye; `"all"` gives every province; a name, a plate code or a list picks some. Turkish letters and case do not matter. | `province="all"`, `province=["Adana", 34]` |
| `save` | Also write the table to a file; the extension picks the type: `.csv`, `.xlsx`, `.dta` (Stata), `.sav` (SPSS), `.parquet`. The table is still returned. | `save="data.xlsx"` |
| `csv_format` | For `.csv`: `"excel"` (default; `;` separator and decimal comma, opens correctly in Turkish Excel) or `"international"` (`,` and a decimal point). | `csv_format="international"` |
| `refresh` | Download again instead of using the cached copy. | `refresh=True` |

Arguments are checked before anything is downloaded: a misspelled province, a month on annual data or a missing extra for `.xlsx` raises an error at once. Some datasets have their own filters as well, such as `sex=` for names or `origin=`/`destination=` for migration; they are listed under each topic below.

## Datasets by topic

Each topic lists its datasets with the columns they return. Every table starts with `year`; tables with a province level also have `level` (`"country"` or `"province"`), `province_code` (plate code) and `province`. Counts are whole numbers and rates are decimals, exactly as TÜİK publishes them (never rounded).

### Population

![Population pyramid of Türkiye, latest year vs 2007](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/population_pyramid.png)

```python
tuik.get("population", province="all", start=2020)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `population` | `total`, `male`, `female` | — | 1927 – 2025, provinces too |
| `population_by_age` | `total`, `male`, `female` per five-year age group | `age_group` (`"0-4"` … `"85+"`), `age_min` | 1935 – 2025, Türkiye only |
| `population_indicators` | `growth_rate`, `density`, `median_age`, `median_age_male`, `median_age_female` | — | 1935 – 2025, provinces too (some columns start later) |
| `age_dependency` | counts by broad age group (`age_0_14`, `age_15_64`, `age_65_plus`, also by sex), their shares, and the total, child and old-age dependency ratios | — | 1935 – 2025, provinces too |
| `marital_status` | `count` | `status` (`total`, `never_married`, `married`, `divorced`, `widowed`, `unknown`), `sex` (`total`, `male`, `female`) | 1935 – 2025, provinces from 2008 |
| `foreign_population` | `total`, `male`, `female` (foreign citizens living in Türkiye) | — | 2008 – 2025, provinces too |
| `citizenship` | `total` | `country_code`, `country` (citizenship) | 2012 – 2025, provinces too |
| `place_of_birth` | `total`, `male`, `female` | `birth_province_code`, `birth_place` (a province, `"Yurt dışı"` or `"Bilinmeyen"`) | 2014 – 2025, provinces too |
| `foreign_born_population` | `total`, `male`, `female` | `country_of_birth` | 2014 – 2025, Türkiye only |

Tables with a breakdown column are long: one row per category, with a `total` row where TÜİK publishes one. Filter with pandas, for example `df[df["sex"] == "female"]`.

### Households

```python
tuik.get("households", province="all", start=2024)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `households` | `households`, `mean_household_size`, and the number of households by type: `one_person`, `single_nuclear_family`, `nuclear_family_plus_others`, `multi_person_no_nuclear` | — | 2008 – 2025, provinces too (`households` from 2012, types from 2014) |
| `household_size` | number of households with 1, 2, … 9 and 10+ members: `size_1` … `size_9`, `size_10_plus` | — | 2012 – 2025, provinces too |

### Births, deaths, marriages, divorces

![Births and deaths in Türkiye per year](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/births_deaths.png)

```python
tuik.get("deaths", province=["Ankara", "İzmir"], start=2023)
```

| id | What you get | Years |
|---|---|---|
| `births` | `births`, `crude_birth_rate` (per 1,000 people), `total_fertility_rate` (children per woman) | 2009 – 2025, provinces too |
| `deaths` | `deaths`, `crude_death_rate`, `infant_deaths`, `infant_mortality_rate`, `under5_deaths`, `under5_mortality_rate` (rates per 1,000) | 2009 – 2025, provinces too |
| `marriages` | `marriages`, `crude_marriage_rate`, `mean_age_first_marriage_male`, `mean_age_first_marriage_female` | 2010 – 2025, provinces too |
| `divorces` | `divorces`, `crude_divorce_rate` | 2001 – 2025, provinces too |

These four have no breakdown columns: one row per year and place. The charts are drawn by `examples/population_pyramid.py` and `examples/births_deaths.py`.

### Migration

![Top 10 provinces by net out-migration](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration.png)

```python
tuik.get("migration", origin="Adana", start=2024)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `migration` | `migrants` between two provinces | `origin_code`, `origin`, `destination_code`, `destination` | 2008 – 2025 |
| `migration_summary` | `inflow`, `outflow`, `net`, `net_migration_rate` (per 1,000) | — | 2008 – 2025, provinces too |
| `migration_reasons` | `count` | `direction` (`in`, `out`), `reason` | 2018 – 2025, provinces too |
| `migration_reasons_by_education` | `count` | `education`, `reason` | 2018 – 2024, Türkiye only |
| `migration_reasons_by_age` | `total`, `male`, `female` | `age_group`, `reason` | 2018 – 2024, Türkiye only |
| `international_migration` | `inflow`, `outflow`, each also by sex | — | 2016 – 2024, provinces too |
| `international_migration_by_country` | `total`, `male`, `female` | `direction` (`in`, `out`), `citizenship` | 2016 – 2024, Türkiye only |

- `migration` filters: `origin=` and `destination=` (names, plate codes or lists). `format="matrix"` with a single `year=` gives an 81 × 81 origin-by-destination table.
- `reason` values: `total`, `job_transfer`, `new_job`, `education`, `family`, `better_housing`, `family_dependent`, `return`, `health_care`, `home_purchase`, `retirement`, `other`, `unknown`.
- In `migration_summary` the Türkiye row has `inflow = outflow` and `net = 0`: inside Türkiye, everyone who leaves a province arrives in another one.

### Names

```python
tuik.get("baby_names", sex="female", start=2024)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `baby_names` | names most often given to newborns: `rank`, `name`, `count` | `sex` | 2018 – 2025, provinces too |
| `common_names` | most common first names of the whole population: `rank`, `name`, `count` | `sex` | 2018 – 2025, provinces too |
| `common_surnames` | most common surnames: `rank`, `surname`, `count` | — | 2018 – 2025, provinces too |

- `sex=`: `"male"` or `"female"` (`"erkek"` and `"kadın"` also work); without it you get both.
- TÜİK publishes only the top 30 ranks per place, year and sex. Names with equal counts share a rank, so a group can have a few more or fewer than 30 rows.
- `name_upper` / `surname_upper` hold TÜİK's upper-case spelling, handy for joining with other sources.
- The first call downloads one table per year and sex, about a second apart; later calls read the cache.

### Prices and labour

These two need a free TÜİK API key; see [API key](#api-key).

```python
tuik.get("inflation", start="2025-01")
```

| id | What you get | Years |
|---|---|---|
| `inflation` | monthly `date`, `cpi` (consumer price index, 2025=100), `monthly_change`, `ytd_change`, `annual_change`, `annual_avg_change` (percent, as published) | 2005-01 onward, Türkiye only |
| `unemployment` | monthly `date`, `unemployment_rate`, `employment_rate`, `participation_rate` (percent, age 15+), each also seasonally adjusted (`_sa`), and `labour_force`, `employed`, `unemployed` (thousand persons) | 2005-01 onward, Türkiye only |

- Both have a `date` column, so they join with one `merge(on="date")`.
- TÜİK rebased the CPI to 2025=100 in January 2026; earlier months are TÜİK's chained back-series. The Labour Force Survey methodology changed in 2021; compare across 2021 with care. Both notes are in `df.attrs["notes"]`.

### Education and housing

```python
tuik.get("education", province="all", start=2024)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `education` | `total`, `male`, `female` and each sex's share of its own total (`male_pct`, `female_pct`), population aged 6+ | `education` (`total`, `illiterate`, `literate_no_school`, `primary_school`, `primary_education`, `lower_secondary`, `upper_secondary`, `higher_education`, `masters_or_higher`, `unknown`) | 2008 – 2025, provinces too |
| `dwellings` | households by tenure (`tenure_owner`, `tenure_tenant`, …), number of rooms, heating type and fuel; `mean_rooms`, `rooms_per_person` | — | 2021 census, provinces too |
| `dwelling_facilities` | households with the facility `inside`, `outside` or `none`, and `total` | `facility` (`piped_water`, `toilet`, `bathroom`) | 2021 census, provinces too |
| `buildings` | households by construction year of the building (`built_1980_or_earlier`, …) and number of floors (`floors_1` … `floors_6_or_more`), `mean_floors` | — | 2021 census, provinces too |

### Maps and provinces

```python
tuik.province_shapes().merge(tuik.get("migration_summary", province="all", start=2025))
```

| id | What you get |
|---|---|
| `provinces` | the 81 provinces: `code` (plate code), `name`, `name_upper` (TÜİK's spelling), `nuts1`, `nuts2`, `nuts3` |
| `province_shapes` | province boundaries as a geopandas `GeoDataFrame`: `province_code`, `province`, `nuts1`–`nuts3`, `geometry` (WGS 84). Needs `pip install "tuik[geo]"`. |

- `province_shapes()` shares `province_code` and `province` with every province-level table, so a map is one `merge` away; then `.plot("net_migration_rate")` draws it (the map at the top of this page: [`examples/net_migration_map.py`](https://github.com/ardaggec17-byte/tuik/blob/main/examples/net_migration_map.py)). `.explore()` gives an interactive map in a notebook (needs `pip install folium mapclassify`).
- The boundary file is downloaded from TÜİK's geographic portal (cip.tuik.gov.tr) on first use and cached; it is not bundled. Only today's 81 provinces have boundaries.
- Province arguments everywhere also accept common short and old names: Afyon, Antep, Urfa, Maraş, K.Maraş, İçel and Elaziz.

## SDMX tables

Beyond the datasets above, `tuik` reaches all of the nearly 600 tables of TÜİK's SDMX service (prices, labour, national accounts, industry, trade, agriculture, traffic, environment and more). Their ids start with `DF_`; `search()` lists them after the catalog datasets, and they need a free [API key](#api-key).

```python
tuik.search("trafik kaza")  # ids such as DF_TRAFIK_KAZA_HAFTANIN_GUNLERI_OLU_YARALI_V1
df = tuik.get("DF_TRAFIK_KAZA_HAFTANIN_GUNLERI_OLU_YARALI_V1", start=2025)
```

| period | kaza_olum_durum | gun | trafik_kaza_gosterge | is_total | value |
|---|---|---|---|---|---|
| 2025 | Kaza Yerinde | Pazartesi | Ölü Sayısı | False | 360 |
| 2025 | Kaza Yerinde | Salı | Ölü Sayısı | False | 319 |
| … | | | | | |
| 2025 | Kaza Yerinde | Toplam | Ölü Sayısı | True | 2541 |

- One row per observation: `period` (as TÜİK publishes it: `2025`, `2025-03`, `2025-Q1`), `date` (first day of the period), then a label column and a `_code` column for every breakdown, `is_total`, `value` and `status`.
- Column names come from TÜİK's Turkish concept names (`gun` = day, `cinsiyet` = sex); labels stay in Turkish as published (English with `lang="en"`, below).
- `is_total` is `True` for a row that sums other rows of the table (a "Toplam" category, a parent code such as an age group with its sub-groups, or Türkiye next to its regions). `df[~df["is_total"]]` keeps only the most detailed rows, so nothing is counted twice.
- Breakdowns with a single value in the whole table are not columns; they are in `df.attrs["constant"]`.
- Each table is checked when downloaded: a `TuikDataWarning` names any total that differs from the sum of its parts in TÜİK's own figures (index and rate tables are not checked).
- `start`, `end`, `save` and `refresh` work as for every dataset (`start="2024-04"`, not `"2024-Q2"`). The table is cached for 7 days.
- Nothing is bundled or hosted: each table is downloaded from TÜİK with your own key. A few tables are over 100 MB and take a few minutes; a warning says so first, and a progress line shows on longer downloads (`progress=False` hides it). A few tables listed by TÜİK have no data yet; `search()` marks them and `get()` says so without downloading.

### What a table holds, and downloading only part of it

```python
info = tuik.sdmx_info("DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1")  # no data downloaded
sea = tuik.get(
    "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1",
    filters={"alici_ortam": "Deniz", "olcu_birimi": "Yüzde"},
)
en = tuik.get("DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1", lang="en")
```

- `sdmx_info()` lists every breakdown with the codes the table actually uses (TÜİK's code lists hold many more), their labels and whether `get()` marks them as totals; it prints a short summary with an example filter. `info.attrs` has the titles, versions and the years with data.
- `filters=` asks TÜİK only for the rows you want. Keys are column names (Turkish or English) or SDMX ids (`"ALICI_ORTAM"`); values are codes or labels, alone or in a list. Case and Turkish letters do not matter. A misspelt column or value raises `ValueError` with suggestions before anything is downloaded.
- `start`/`end` are sent to TÜİK too, so only those years are downloaded.
- `lang="en"` gives TÜİK's English labels and English column names (`receiving_bodies`, `treatment_status`); codes, values and `is_total` are the same in both languages.

### Checking a table, following its revisions, downloading many

```python
report = tuik.quality(
    "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"
)  # what is missing or inconsistent
changed = tuik.revisions(
    "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"
)  # what TÜİK changed since your copy
tuik.download(["DF_TARMSAL_ALET", "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1", "births"], "data")
tuik.update_catalog()  # tables TÜİK added since this version of tuik
```

- `quality()` returns one row per finding: totals that differ from the sum of their parts (with the sum in `expected`), values published empty (with TÜİK's reason), periods a series skips, and series that stop early. `report.attrs["summary"]` has the counts. A finding is something to look at, not always an error: TÜİK hides confidential values and ends old series on purpose.
- `revisions()` compares the table with the copy in your cache and returns every value TÜİK revised, removed or filled in later, with the old and new numbers. The first call only keeps a copy, so call it once for the tables you follow. `get()` also warns when a new download changes old values. `clear_cache()` deletes these records.
- `download()` saves each table to its own file (`<id>.csv`, or `format="xlsx"`, `"dta"`, `"sav"`, `"parquet"`), one at a time. Files already there are skipped, so run the same call again to continue after an interruption. It returns the status of every table.
- `update_catalog()` downloads TÜİK's current list of tables (two small requests) and returns what is new, removed or updated; `search()` and `get()` use the new list from then on.

## API key

`inflation`, `unemployment` and the `DF_` tables come from TÜİK's official SDMX web service, which needs a free personal API key. Every other dataset works without one.

1. Create an account at [veriportali.tuik.gov.tr](https://veriportali.tuik.gov.tr) and sign in.
2. On the "Kullanıcı Bilgileri" (user details) page, verify your phone by SMS and generate an API key. Without a Turkish phone number, write to info@tuik.gov.tr to request access.
3. Put the key in the `TUIK_API_KEY` environment variable, then restart Python:

```powershell
# Windows (PowerShell)
[Environment]::SetEnvironmentVariable("TUIK_API_KEY", "<your key>", "User")
```

```bash
# macOS / Linux (add the line to ~/.bashrc or ~/.zshrc)
export TUIK_API_KEY="<your key>"
```

```python
# Colab / Jupyter, for this session only
import os

os.environ["TUIK_API_KEY"] = "<your key>"
```

Never paste your key into code or notebooks you share. Without a key, the functions raise `tuik.TuikAuthError` with these steps. The key is read only when data must be downloaded: a table downloaded in the last 7 days comes from the cache, and if the key stops working an older cached copy is returned with a warning. The service is slow and asks clients to wait between requests, so a first download can take up to a minute.

## Tips

**Spyder and Jupyter**

- In Spyder, running a file (F5) shows only what is printed: use `print(df)`, or open the table in the Variable Explorer.
- `%pip install` does not work in Spyder's console. Install from a terminal with the Python that Spyder uses: `python -m pip install -U tuik`.
- `AttributeError: module 'tuik' has no attribute ...` means an older version is installed: run `pip install -U tuik` and restart the kernel.

**Cache**

- Downloads are cached on your computer for 7 days (on Windows under `%LOCALAPPDATA%\tuik\Cache`). A second call is instant and works offline.
- `refresh=True` downloads again; `tuik.clear_cache()` deletes the cache; `TUIK_CACHE_DIR` moves it.
- If TÜİK cannot be reached and an older copy exists, it is returned with a warning.
- Large downloads (such as `migration`) show a progress bar; `TUIK_PROGRESS=0` turns it off.

**Where a number comes from**

Every table carries its source in `df.attrs` (`source`, `source_url`, `retrieved_at`, `tuik_version`). pandas `merge` and `concat` drop these, so call `tuik.cite(df)` on the table `tuik` returned, not on a merged one.

## Data notes

- Before 2007 only census years exist (1927, 1935, 1940, …, 1990, 2000); from 2007 the data is annual. Missing years are not filled in.
- Provinces are historical: 62 in 1927, 73 in 1990, 81 from 2000. Old names are mapped to today's provinces (İçel to Mersin); abolished units keep TÜİK's name with an empty `province_code`.
- TÜİK's own figures are inconsistent in a few places (for example Amasya in 1960). `tuik` does not correct or hide them; it warns with `TuikDataWarning` when a check fails. A change in TÜİK's service raises `TuikResponseError`.
- Errors and warnings can be imported from `tuik`: `TuikError` (base), `TuikConnectionError`, `TuikResponseError`, `TuikAuthError`, `ProvinceNotFoundError`, `TuikDataWarning`.

## Citing

**Always credit TÜİK as the source of the data.** TÜİK's [legal notice](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari) allows reuse of its published data without permission, provided the source is cited. Citing this package as well is appreciated.

```python
tuik.cite(df)  # TÜİK source and download date of a result, plus the package
```

See also [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## Older functions

`tuik.datasets()` and `tuik.dataset()` are deprecated since 0.6.0: they show a `FutureWarning` and will be removed in a future version. Use `tuik.search()` to list datasets and `tuik.get(id)` to download them. Until then, `dataset(name)` still returns the portal's tables with TÜİK's original Turkish column headers.

## See also

For TÜİK's general catalog see [pytuik](https://pypi.org/project/pytuik/).

## License

MIT, see [LICENSE](https://github.com/ardaggec17-byte/tuik/blob/main/LICENSE).
