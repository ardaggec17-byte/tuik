# tuik

[Türkçe](https://github.com/ardaggec17-byte/tuik/blob/main/README.tr.md) | English

Turkish official statistics as tidy pandas tables, in one line of Python. `tuik` downloads data from TÜİK (Turkish Statistical Institute), checks it, and returns a clean `DataFrame` with English column names, ready to analyse or save to Excel, Stata or SPSS.

```python
import tuik

tuik.search("population")  # find a dataset
df = tuik.get("population", province="all", start=2020)  # download it
```

**[Documentation](https://ardaggec17-byte.github.io/tuik/en/)** · [Quick start](https://ardaggec17-byte.github.io/tuik/en/quickstart/) · [Examples](https://ardaggec17-byte.github.io/tuik/en/recipes/) · [Datasets](https://ardaggec17-byte.github.io/tuik/en/datasets/) · [Questions](https://ardaggec17-byte.github.io/tuik/en/faq/)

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

Python 3.10 or newer. For Excel files use `pip install "tuik[excel]"`; SPSS, Parquet and maps have [their own extras](https://ardaggec17-byte.github.io/tuik/en/install/). No TÜİK statistics are bundled: data is downloaded from TÜİK when you ask for it and cached on your computer.

## What is in it

- **31 ready datasets:** population, migration, births, deaths, marriages, names, education, housing, inflation and unemployment. Most have province data. [List and columns](https://ardaggec17-byte.github.io/tuik/en/datasets/)
- **TÜİK's nearly 600 SDMX tables:** prices, labour, national accounts, trade, agriculture, traffic, environment and more. [How to use them](https://ardaggec17-byte.github.io/tuik/en/sdmx/)
- **Data checks:** totals that do not add up, empty values, and numbers TÜİK changed later. [More](https://ardaggec17-byte.github.io/tuik/en/checks/)
- **Saving with the source:** `.xlsx`, `.csv`, `.dta`, `.sav` and `.parquet`.

## Example

Search in Turkish or English; every result ends with a line of code you can copy. Add `save=` to write the table to a file as well:

```python
tuik.search("education")
df = tuik.get("education", start=2020, end=2024, save="education.xlsx")
```

| year | level | province | education | total | male | female |
|---|---|---|---|---|---|---|
| 2020 | country | Türkiye | total | 74910574 | 37472720 | 37437854 |
| 2020 | country | Türkiye | illiterate | 1914783 | 262501 | 1652282 |
| 2020 | country | Türkiye | literate_no_school | 7638845 | 3251226 | 4387619 |
| … | | | | | | |

SDMX tables work the same way, with ids that start with `DF_`:

```python
tuik.search("sales to foreigners")
tuik.sdmx_info("DF_YABANCILARA_SATIS_V3", lang="en")  # what the table holds
df = tuik.get("DF_YABANCILARA_SATIS_V3", start=2020, lang="en")
```

## API key

`inflation`, `unemployment` and the `DF_` tables need a free personal API key from TÜİK. Every other dataset works without one.

1. Create an account at [veriportali.tuik.gov.tr](https://veriportali.tuik.gov.tr) and sign in.
2. On the "Kullanıcı Bilgileri" (user details) page, verify your phone by SMS and generate an API key.
3. Put the key in the `TUIK_API_KEY` environment variable, then restart Python.

[Commands for Windows, macOS, Linux and Colab](https://ardaggec17-byte.github.io/tuik/en/api-key/). Never paste your key into code you share.

## Citing

**Always credit TÜİK as the source of the data.** TÜİK's [legal notice](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari) allows reuse of its published data without permission, provided the source is cited. `tuik.cite(df)` writes a ready citation. Citing this package as well is appreciated; see [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## License

MIT, see [LICENSE](https://github.com/ardaggec17-byte/tuik/blob/main/LICENSE). [Changelog](https://github.com/ardaggec17-byte/tuik/blob/main/CHANGELOG.md) · [Report a problem](https://github.com/ardaggec17-byte/tuik/issues)
