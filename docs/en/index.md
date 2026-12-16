# tuik

**Turkish official statistics in one line of Python.**

`tuik` downloads population, migration, births, names, education, inflation, unemployment and more from TÜİK (the Turkish Statistical Institute), checks the data, and returns a clean pandas table with English column names. No Excel files to download, no merged cells to untangle.

```python
import tuik

tuik.search("population")  # find a dataset
df = tuik.get("population", province="all", start=2020)  # download it
```

[Quick start](quickstart.md){ .md-button .md-button--primary }
[Examples](recipes.md){ .md-button }

![Map of net internal migration rate by province](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

## What is in it

- **31 ready datasets:** population, migration, births, deaths, marriages, names, education, housing, inflation, unemployment. Most have province data. [See the list](datasets.md)
- **TÜİK's nearly 600 SDMX tables:** prices, labour, trade, agriculture, traffic, environment. [How to use them](sdmx.md)
- **Data checks:** totals that do not add up, empty values, numbers TÜİK changed later. [More](checks.md)
- **Saving:** Excel, CSV, Stata, SPSS and Parquet, with the source written alongside.

## Where to start

| You want | Page |
|---|---|
| To use it for the first time | [Install](install.md), then [Quick start](quickstart.md) |
| Code to copy | [Examples](recipes.md) |
| Inflation, unemployment or a `DF_` table | [API key](api-key.md) (free) |
| To fix something that did not work | [Questions](faq.md) |
| To cite the data | [Citing](notes.md) |

!!! note "Unofficial"
    This project is not affiliated with or endorsed by TÜİK. TÜİK is the source of the data; credit it in your work.
