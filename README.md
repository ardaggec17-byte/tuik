# tuik

[Türkçe](https://github.com/ardaggec17-byte/tuik/blob/main/README.tr.md) | English

Unofficial Python client for TÜİK (Turkish Statistical Institute) population and migration data.

> This is an unofficial project. It is not affiliated with, endorsed by, or connected to TÜİK (Turkish Statistical Institute).

[![PyPI](https://img.shields.io/pypi/v/tuik)](https://pypi.org/project/tuik/)
[![Python versions](https://img.shields.io/pypi/pyversions/tuik)](https://pypi.org/project/tuik/)
[![CI](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml)
[![Live service check](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml)

![Top 10 provinces by net out-migration, 2008-2025](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration.png)

## Install

```bash
pip install tuik
```

Requires Python 3.10 or newer. Data is downloaded from TÜİK on first use; no TÜİK statistics are bundled with the package.

## Usage

### `tuik.migration()`

Province-to-province internal migration, one row per origin/destination pair per year (2008 onwards).

```python
import tuik

tuik.migration(year=2024, origin="Adana").head()
```

```
   year  origin_code origin  destination_code     destination  migrants
0  2024            1  Adana                 2        Adıyaman       755
1  2024            1  Adana                 3  Afyonkarahisar       252
2  2024            1  Adana                 4            Ağrı       137
3  2024            1  Adana                 5          Amasya       122
4  2024            1  Adana                 6          Ankara      3684
```

Use `format="matrix"` with a single `year` for an 81 x 81 origin-by-destination matrix.

### `tuik.population()`

Total, male and female population. By default only the Türkiye total; `province="all"` returns all provinces, or pass names / plate codes.

```python
tuik.population().head()
```

```
   year    level  province_code province     total      male    female
0  1927  country           <NA>  Türkiye  13648270   6563879   7084391
1  1935  country           <NA>  Türkiye  16158018   7936770   8221248
2  1940  country           <NA>  Türkiye  17820950   8898912   8922038
3  1945  country           <NA>  Türkiye  18790174   9446580   9343594
4  1950  country           <NA>  Türkiye  20947188  10527085  10420103
```

```python
tuik.population(province="all", year=2024).head()
```

```
   year     level  province_code        province    total     male   female
0  2024  province              1           Adana  2280484  1140836  1139648
1  2024  province              2        Adıyaman   611037   309540   301497
2  2024  province              3  Afyonkarahisar   750193   375263   374930
3  2024  province              4            Ağrı   499801   258828   240973
4  2024  province              5          Amasya   342378   171766   170612
```

### `tuik.population_by_age()`

Population of Türkiye by five-year age group.

```python
tuik.population_by_age(year=2024).head()
```

```
   year age_group  age_min    total     male   female
0  2024       0-4        0  5082386  2606763  2475623
1  2024       5-9        5  6385085  3274360  3110725
2  2024     10-14       10  6459094  3314979  3144115
3  2024     15-19       15  6428530  3298654  3129876
4  2024     20-24       20  6334629  3235130  3099499
```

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
