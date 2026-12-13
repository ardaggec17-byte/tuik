# tuik

[Türkçe](https://github.com/ardaggec17-byte/tuik/blob/main/README.tr.md) | English

Turkish official statistics as tidy pandas tables, in one line of Python. `tuik` downloads population, migration, births, deaths, marriages, names, education, housing, inflation and unemployment data from TÜİK (Turkish Statistical Institute), checks it, and returns a clean `DataFrame` with English column names, ready to analyse or save to Excel, Stata or SPSS.

```python
import tuik

tuik.search("nüfus")  # find a dataset
df = tuik.get("population", province="all", start=2020)  # download it
```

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

## Usage

### `tuik.provinces()`

Static reference list of the 81 provinces (plate code, name, TÜİK upper-case spelling, NUTS codes). Province arguments elsewhere accept names (case- and Turkish-character-insensitive) or plate codes.

```python
tuik.provinces().head()
```

```
   code            name      name_upper nuts1 nuts2  nuts3
0     1           Adana           ADANA   TR6  TR62  TR621
1     2        Adıyaman        ADIYAMAN   TRC  TRC1  TRC12
2     3  Afyonkarahisar  AFYONKARAHİSAR   TR3  TR33  TR332
3     4            Ağrı            AĞRI   TRA  TRA2  TRA21
4     5          Amasya          AMASYA   TR8  TR83  TR834
```

A full walk-through, including the chart above, is in [`examples/internal_migration.ipynb`](https://github.com/ardaggec17-byte/tuik/blob/main/examples/internal_migration.ipynb) (`pip install "tuik[examples]"` for matplotlib).

## More datasets (v0.2)

Twelve more functions return clean DataFrames from TÜİK's Population Statistics Portal. All share the signature `tuik.<function>(province=None, year=None, refresh=False)`, behave like `population()` for `province` and `year`, and start with the columns `year, level, province_code, province`. Counts are nullable `Int64`; rates, ages and averages are `Float64`. Values are exactly as TÜİK publishes them (never rounded). Year ranges below apply to both Türkiye and provinces unless stated; newer years appear when TÜİK publishes them.

| Function | Main columns | Years |
|---|---|---|
| `births()` | `births`, `crude_birth_rate`, `total_fertility_rate` | 2009-2025 |
| `deaths()` | `deaths`, `crude_death_rate`, `infant_deaths`, `infant_mortality_rate`, `under5_deaths`, `under5_mortality_rate` | 2009-2025 |
| `marriages()` | `marriages`, `crude_marriage_rate`, `mean_age_first_marriage_male`, `mean_age_first_marriage_female` | 2010-2025 |
| `divorces()` | `divorces`, `crude_divorce_rate` | 2001-2025 |
| `migration_summary()` | `inflow`, `outflow`, `net`, `net_migration_rate` | 2008-2025 |
| `international_migration()` | `inflow`, `inflow_male`, `inflow_female`, `outflow`, `outflow_male`, `outflow_female` | 2016-2024 |
| `migration_reasons()` | long: `direction` (`in`/`out`), `reason`, `count` | 2018-2025 |
| `population_indicators()` | `growth_rate`, `density`, `median_age`, `median_age_male`, `median_age_female` | Türkiye 1935-2025; provinces: `density` 1935-, `median_age*` 1985-, `growth_rate` 2008- |
| `age_dependency()` | `total`, `age_0_14`, `age_15_64`, `age_65_plus` (plus `male_*`/`female_*`), `share_*`, dependency ratios | 1935-2025 (no 1940 for provinces) |
| `households()` | `households`, `mean_household_size`, `one_person`, `nuclear_family_plus_others`, `single_nuclear_family`, `multi_person_no_nuclear` | 2008-2025 (`households` 2012-, household types 2014-, `mean_household_size` 2008-) |
| `marital_status()` | long: `status`, `sex`, `count` | Türkiye 1935-2025; provinces 2008-2025 |
| `foreign_population()` | `total`, `male`, `female` | 2008-2025 |

```python
tuik.deaths(province=["Ankara", "İzmir"], year=2023)
```

```
   year     level  province_code province  deaths  crude_death_rate  infant_deaths  infant_mortality_rate  under5_deaths  under5_mortality_rate
0  2023  province              6   Ankara   29856               5.1            463                    8.5            566                   10.3
1  2023  province             35    İzmir   30842               6.9            317                    8.1            384                    9.8
```

```python
tuik.births(year=2023)  # Türkiye
tuik.marriages(year=2023)
tuik.divorces(year=2023)
tuik.international_migration(province="İstanbul", year=2024)
tuik.population_indicators(year=2024)
tuik.age_dependency(year=2024)
tuik.households(year=2024)
tuik.foreign_population(year=2024)
```

`migration_reasons()` and `marital_status()` are long tables:

```python
tuik.migration_reasons(province="Ankara", year=2024).head()
```

```
   year     level  province_code province direction        reason   count
0  2024  province              6   Ankara        in         total  202402
1  2024  province              6   Ankara        in  job_transfer   24074
2  2024  province              6   Ankara        in       new_job   19217
3  2024  province              6   Ankara        in     education   32839
4  2024  province              6   Ankara        in        family   11609
```

**`migration_summary()` and the Türkiye row.** For provinces it gives `inflow`, `outflow` and `net`. TÜİK publishes only a single "total internal migration" figure for Türkiye, and in internal migration the people leaving are the same people arriving, so the Türkiye rows have `inflow = outflow = total`, `net = 0` and `net_migration_rate = 0.0`.

```python
tuik.migration_summary(province=["Ankara", "İstanbul"], year=2024)
```

```
   year     level  province_code  province  inflow  outflow    net  net_migration_rate
0  2024  province              6    Ankara  202402   150373  52029                 8.9
1  2024  province             34  İstanbul  395485   369453  26032                 1.6
```

**Province aliases.** Common short and old names are accepted: Afyon, Antep, Urfa, Maraş, K.Maraş, İçel and Elaziz (in addition to the official names and plate codes).

### `tuik.datasets()` and `tuik.dataset()` (deprecated)

> Deprecated in 0.6.0: they show a `FutureWarning` and will be removed in a future version. Use `tuik.search()` to list datasets and `tuik.get(id)` to download them.

`datasets()` lists the 50 datasets of the portal's catalog (`name`, `title_tr`, `topic`, `function`, `supported`, `page`). `dataset()` returns any of the 27 supported ones with TÜİK's original Turkish column headers.

```python
tuik.datasets().head(3)
```

```
            name                 title_tr   topic function  supported   page
0     CanliDogum       Canlı Doğum Sayısı  births   births       True  Dogum
1  KabaDogumHizi          Kaba Doğum Hızı  births   births       True  Dogum
2   ToplamDoHizi  Toplam Doğurganlık Hızı  births   births       True  Dogum
```

```python
tuik.dataset("CanliDogum", year=2023)
```

```
   year    level  province_code province  Canlı Dogum Sayısı
0  2023  country           <NA>  Türkiye              963075
```

Unsupported datasets (they need extra filters) raise a `ValueError`; unknown names get a close-match suggestion. For `dataset()`, the Türkiye and province tables of a dataset may have different columns (for example `UlkeIciGoc`).

## Names (v0.3)

Three functions return TÜİK's name statistics for Türkiye and the provinces, from 2018 onward:

| Function | What it returns |
|---|---|
| `baby_names(sex=None, province=None, year=None, refresh=False)` | Names most often given to newborns |
| `common_names(sex=None, province=None, year=None, refresh=False)` | Most common first names of the whole population |
| `common_surnames(province=None, year=None, refresh=False)` | Most common surnames |

`province` and `year` work as in `population()` (`year=None` returns every available year). `sex` is `None` (both), `"male"` or `"female"` (`"erkek"` and `"kadın"` also work). Columns are `year, level, province_code, province, sex, rank, name, count, name_upper`; `common_surnames()` has no `sex` and uses `surname` and `surname_upper`. With `year=None`, one table per year (and per sex) is downloaded, roughly 1 s apart, so the first call takes a while; later calls read the cache.

```python
tuik.baby_names(sex="female", year=2024).head(3)
```

```
   year    level  province_code province     sex  rank    name  count name_upper
0  2024  country           <NA>  Türkiye  female     1   Defne   7447      DEFNE
1  2024  country           <NA>  Türkiye  female     2    Asel   7337       ASEL
2  2024  country           <NA>  Türkiye  female     3  Zeynep   6523     ZEYNEP
```

```python
tuik.common_names(sex="male", year=2024).head(3)
```

```
   year    level  province_code province   sex  rank     name    count name_upper
0  2024  country           <NA>  Türkiye  male     1   Mehmet  1285141     MEHMET
1  2024  country           <NA>  Türkiye  male     2  Mustafa  1066554    MUSTAFA
2  2024  country           <NA>  Türkiye  male     3    Ahmet   863817      AHMET
```

```python
tuik.common_surnames(year=2024).head(3)
```

```
   year    level  province_code province  rank surname    count surname_upper
0  2024  country           <NA>  Türkiye     1  Yılmaz  1174516        YILMAZ
1  2024  country           <NA>  Türkiye     2    Kaya   894360          KAYA
2  2024  country           <NA>  Türkiye     3   Demir   871107         DEMİR
```

Top 5 baby names in Türkiye, 2024:

| Rank | Boys | Count | Girls | Count |
|---|---|---|---|---|
| 1 | Alparslan | 8070 | Defne | 7447 |
| 2 | Göktuğ | 5674 | Asel | 7337 |
| 3 | Yusuf | 4870 | Zeynep | 6523 |
| 4 | Metehan | 4756 | Asya | 5029 |
| 5 | Ömer Asaf | 4237 | Gökçe | 4754 |

Notes:

- TÜİK publishes only the top 30 ranks per place, year and sex.
- Names with equal counts share a rank, so a group can have more than 30 rows (or fewer, when ranks are skipped after a tie).
- Data is available from 2018.
- `name` and `surname` are TÜİK's upper-case spelling converted to Turkish title case ("İLAYDA" becomes "İlayda"); `name_upper` and `surname_upper` keep TÜİK's original spelling.

## Maps (v0.4)

`tuik.province_shapes()` returns the boundaries of the 81 provinces as a geopandas `GeoDataFrame`, with the same `province_code` and `province` columns as every other province-level table, so a map is one `merge` away. It needs the optional map extra:

```bash
pip install "tuik[geo]"
```

```python
import tuik

net = tuik.migration_summary(province="all", year=2025)
m = tuik.province_shapes().merge(net, on=["province_code", "province"])
m.plot("net_migration_rate", cmap="RdBu", legend=True)  # static image (matplotlib)
m.explore("net_migration_rate")  # interactive map in a notebook
```

![Net internal migration rate by province, 2025](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

The full script for this figure is [`examples/net_migration_map.py`](examples/net_migration_map.py).

- Columns: `province_code` (Int64), `province`, `nuts1`, `nuts2`, `nuts3`, `geometry`; one row per province, coordinates in WGS 84 (EPSG:4326).
- Merge on both `province_code` and `province`, so pandas does not create `province_x` / `province_y`.
- `.explore()` also needs `pip install folium mapclassify`.
- The boundary file comes from the TÜİK geographic statistics portal (cip.tuik.gov.tr). It is downloaded on first use and cached like the other data; it is not bundled with the package. Province names and NUTS codes come from `tuik.provinces()`.
- Only today's 81 provinces have boundaries. Historical provinces (for example in 1927 population tables) have no `province_code` and drop out of the merge.
- Cite TÜİK as the source of the map data, as for every other table (`tuik.cite(df)`).

## Inflation and unemployment (v0.5)

`tuik.inflation()` and `tuik.unemployment()` return monthly national series from January 2005, one row per month, with a `date` column, so they join with a single `merge`:

```python
import tuik

df = tuik.inflation().merge(tuik.unemployment(), on="date")
df[["date", "annual_change", "unemployment_rate_sa"]].tail()
```

Output on 2026-12-04 (the merge keeps months present in both tables):

```
          date  annual_change  unemployment_rate_sa
257 2026-06-01          32.11                   7.7
258 2026-07-01          31.75                   8.2
259 2026-08-01          31.51                   7.8
260 2026-09-01          29.73                   8.4
261 2026-10-01          29.77                   8.3
```

- `inflation()` columns: `date`, `cpi` (consumer price index, 2025=100), `monthly_change`, `ytd_change` (on December of the previous year), `annual_change`, `annual_avg_change` (twelve-month averages); changes in percent, as published.
- `unemployment()` columns: `date`, `unemployment_rate`, `employment_rate`, `participation_rate` (percent, age 15+, both sexes), each also seasonally adjusted (`_sa`), and `labour_force`, `employed`, `unemployed` (thousand persons, not seasonally adjusted).
- TÜİK rebased the CPI to 2025=100 in January 2026; earlier months are TÜİK's chained back-series, and rates of change are as published. TÜİK changed the Labour Force Survey methodology in 2021; check TÜİK's metadata before comparing across 2021. Both notes are in `df.attrs["notes"]`.

### Your TÜİK API key

These two functions use TÜİK's official SDMX web service, which needs a free personal API key. Every other function in this package works without one.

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

## Saving results

Pass `save=` to any data function or to `tuik.get()` (see [Quick start](#quick-start)):

```python
df = tuik.population(province="all", start=2020, end=2024, save="population.xlsx")
```

You can also save the returned DataFrame with pandas, e.g. `df.to_csv("population.csv", index=False, encoding="utf-8-sig")`.

The on-disk cache (see below) is an internal download cache, not your data; do not rely on it and do not edit it.

## Spyder and Jupyter

- In Spyder, running a file (F5) shows only what is printed. Use `print(df)`, or open the table in the Variable Explorer.
- `%pip install` does not work in Spyder's console. Install from a system terminal with the Python that Spyder uses: `python -m pip install -U tuik`.
- `AttributeError: module 'tuik' has no attribute ...` means an older version is installed: run `pip install -U tuik` and restart the kernel.

## Caching

Downloaded responses are cached on disk (`platformdirs` user cache directory, e.g. `%LOCALAPPDATA%\tuik\Cache` on Windows) and reused for 7 days.

- `refresh=True` ignores the cache and downloads again.
- `tuik.clear_cache()` deletes all cached files.
- `TUIK_CACHE_DIR` overrides the cache location.
- The migration download takes about 1-2 minutes and shows a progress bar; set `TUIK_PROGRESS=0` to turn it off.
- If TÜİK cannot be reached and an expired cache exists, the old data is returned with a warning.

Every result carries provenance in `df.attrs` (`source`, `source_url`, `retrieved_at`, `tuik_version`).

## Data notes

- Before 2007 only census years are available (1927, 1935, 1940, ..., 1990, 2000); from 2007 on the data is annual. Missing years are not filled in.
- Provinces are historical: 62 in 1927, 73 in 1990, 81 from 2000. Old names are mapped to today's provinces (e.g. İçel to Mersin); abolished units keep TÜİK's name with an empty `province_code`.
- The source itself is inconsistent in places (for example the 1960 Amasya figures). The package does not correct or hide such data; it emits a `TuikDataWarning` for unexpected inconsistencies, and known exceptions are listed in the code. Structural changes in TÜİK's responses raise `TuikResponseError`.
- Data is downloaded from TÜİK's population portal at use time; no TÜİK statistics are bundled.
- pandas `merge` and `concat` drop `df.attrs`, so call `tuik.cite(df)` on a table returned by `tuik`, not on a merged one.
- Errors and warnings: `TuikError` (base), `TuikConnectionError`, `TuikResponseError`, `ProvinceNotFoundError` and `TuikDataWarning` can be imported directly from `tuik`, e.g. `from tuik import TuikResponseError`.

## Citing

**Always credit TÜİK as the source of the data.** TÜİK's [legal notice](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari) allows reuse of its published data without permission, provided the source is cited. When you publish results, cite TÜİK (for example with `tuik.cite(df)`); citing this package as well is appreciated.

```python
tuik.cite()  # cite the package
tuik.cite(df)  # also credit the TÜİK source and retrieval date of a result
```

See also [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## See also

For TÜİK's general catalog see [pytuik](https://pypi.org/project/pytuik/).

## License

MIT, see [LICENSE](https://github.com/ardaggec17-byte/tuik/blob/main/LICENSE).
