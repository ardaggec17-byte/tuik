# Datasets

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

Each topic lists its datasets with the columns they return. Every table starts with `year`; tables with a province level also have `level` (`"country"` or `"province"`), `province_code` (plate code) and `province`. Counts are whole numbers and rates are decimals, exactly as TÜİK publishes them (never rounded).

## Population

![Population pyramid of Türkiye, latest year vs 2007](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/population_pyramid.png)

```python
tuik.get("population", province="all", start=2020)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `population` | `total`, `male`, `female` | — | 1927 – 2025, provinces too |
| `population_by_age` | `total`, `male`, `female` per five-year age group | `age_group` (`"0-4"` … `"85+"`), `age_min` | 1935 – 2025, Türkiye only |
| `population_indicators` | `growth_rate`, `density`, `median_age`, `median_age_male`, `median_age_female` | — | 1935 – 2025, provinces too (some columns start later) |
| `age_dependency` | counts by broad age group (`age_0_14`, `age_15_64`, `age_65_plus`, by sex with `_male` and `_female` at the end), their shares (`_pct`), and the total, child and old-age dependency ratios | — | 1935 – 2025, provinces too |
| `marital_status` | `count` | `status` (`total`, `never_married`, `married`, `divorced`, `widowed`, `unknown`), `sex` (`total`, `male`, `female`) | 1935 – 2025, provinces from 2008 |
| `foreign_population` | `total`, `male`, `female` (foreign citizens living in Türkiye) | — | 2008 – 2025, provinces too |
| `citizenship` | `total` | `country_code`, `country` (citizenship) | 2012 – 2025, provinces too |
| `place_of_birth` | `total`, `male`, `female` | `birth_province_code`, `birth_place` (a province, `"Yurt dışı"` or `"Bilinmeyen"`) | 2014 – 2025, provinces too |
| `foreign_born_population` | `total`, `male`, `female` | `country_of_birth` | 2014 – 2025, Türkiye only |

Tables with a breakdown column are long: one row per category, with a `total` row where TÜİK publishes one. Filter with pandas, for example `df[df["sex"] == "female"]`.

## Households

```python
tuik.get("households", province="all", start=2024)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `households` | `households`, `mean_household_size`, and the number of households by type: `one_person`, `single_nuclear_family`, `nuclear_family_plus_others`, `multi_person_no_nuclear` | — | 2008 – 2025, provinces too (`households` from 2012, types from 2014) |
| `household_size` | number of households with 1, 2, … 9 and 10+ members: `size_1` … `size_9`, `size_10_plus` | — | 2012 – 2025, provinces too |

## Births, deaths, marriages, divorces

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

## Migration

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
| `international_migration_by_country` | `total`, `male`, `female` | `direction` (`in`, `out`), `country` (citizenship) | 2016 – 2024, Türkiye only |

- `migration` filters: `origin=` and `destination=` (names, plate codes or lists). `format="matrix"` with a single `year=` gives an 81 × 81 origin-by-destination table.
- `reason` values: `total`, `job_transfer`, `new_job`, `education`, `family`, `better_housing`, `family_dependent`, `return`, `health_care`, `home_purchase`, `retirement`, `other`, `unknown`.
- In `migration_summary` the Türkiye row has `inflow = outflow` and `net = 0`: inside Türkiye, everyone who leaves a province arrives in another one.

## Names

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

## Prices and labour

These two need a free TÜİK API key; see [API key](api-key.md).

```python
tuik.get("inflation", start="2025-01")
```

| id | What you get | Years |
|---|---|---|
| `inflation` | monthly `date`, `cpi` (consumer price index, 2025=100), `monthly_change`, `ytd_change`, `annual_change`, `annual_avg_change` (percent, as published) | 2005-01 onward, Türkiye only |
| `unemployment` | monthly `date`, `unemployment_rate`, `employment_rate`, `participation_rate` (percent, age 15+), each also seasonally adjusted (`_sa`), and `labour_force`, `employed`, `unemployed` (thousand persons) | 2005-01 onward, Türkiye only |

- Both have a `date` column, so they join with one `merge(on="date")`.
- TÜİK rebased the CPI to 2025=100 in January 2026; earlier months are TÜİK's chained back-series. The Labour Force Survey methodology changed in 2021; compare across 2021 with care. Both notes are in `df.attrs["notes"]`.

## Education and housing

```python
tuik.get("education", province="all", start=2024)
```

| id | What you get | Breakdown columns | Years |
|---|---|---|---|
| `education` | `total`, `male`, `female` and each sex's share of its own total (`male_pct`, `female_pct`), population aged 6+ | `education` (`total`, `illiterate`, `literate_no_school`, `primary_school`, `primary_education`, `lower_secondary`, `upper_secondary`, `higher_education`, `masters_or_higher`, `unknown`) | 2008 – 2025, provinces too |
| `dwellings` | households by tenure (`tenure_owner`, `tenure_tenant`, …), number of rooms, heating type and fuel; `mean_rooms`, `rooms_per_person` | — | 2021 census, provinces too |
| `dwelling_facilities` | households with the facility `inside`, `outside` or `none`, and `total` | `facility` (`piped_water`, `toilet`, `bathroom`) | 2021 census, provinces too |
| `buildings` | households by construction year of the building (`built_1980_or_earlier`, …) and number of floors (`floors_1` … `floors_6_or_more`), `mean_floors` | — | 2021 census, provinces too |

## Maps and provinces

```python
tuik.province_shapes().merge(tuik.get("migration_summary", province="all", start=2025))
```

| id | What you get |
|---|---|
| `provinces` | the 81 provinces: `province_code` (plate code), `province`, `province_upper` (TÜİK's spelling), `nuts1`, `nuts2`, `nuts3` |
| `province_shapes` | province boundaries as a geopandas `GeoDataFrame`: `province_code`, `province`, `nuts1`–`nuts3`, `geometry` (WGS 84). Needs `pip install "tuik[geo]"`. |

- `province_shapes()` shares `province_code` and `province` with every province-level table, so a map is one `merge` away; then `.plot("net_migration_rate")` draws it (an example: [`examples/net_migration_map.py`](https://github.com/ardaggec17-byte/tuik/blob/main/examples/net_migration_map.py)). `.explore()` gives an interactive map in a notebook (needs `pip install folium mapclassify`).
- The boundary file is downloaded from TÜİK's geographic portal (cip.tuik.gov.tr) on first use and cached; it is not bundled. Only today's 81 provinces have boundaries.
- Province arguments everywhere also accept common short and old names: Afyon, Antep, Urfa, Maraş, K.Maraş, İçel and Elaziz.
