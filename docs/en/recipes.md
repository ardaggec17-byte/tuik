# Examples

Short pieces of code to copy and run. The outputs were downloaded from TÜİK on 16 December 2026; you may get newer numbers. Charts need `pip install matplotlib`.

## Chart inflation

Needs an [API key](api-key.md).

```python
import matplotlib.pyplot as plt
import tuik

df = tuik.get("inflation", start="2020-01")
df.plot(x="date", y="annual_change", title="Annual inflation (%)", legend=False)
plt.show()
```

![Annual inflation since January 2020](img/inflation.png)

## Put inflation next to unemployment

Both tables have a `date` column, so one line joins them. Needs an [API key](api-key.md).

```python
import tuik

inflation = tuik.get("inflation", start="2024-01")
unemployment = tuik.get("unemployment", start="2024-01")
df = inflation.merge(unemployment, on="date")
print(df[["date", "annual_change", "unemployment_rate_sa"]].tail(3))
```

| date | annual_change | unemployment_rate_sa |
|---|---|---|
| 2026-08-01 | 31.51 | 7.8 |
| 2026-09-01 | 29.73 | 8.4 |
| 2026-10-01 | 29.77 | 8.3 |

`_sa` means seasonally adjusted.

## Where people move from one province

```python
import tuik

df = tuik.get("migration", origin="Adana", start=2025)
print(df.nlargest(5, "migrants")[["destination", "migrants"]])
```

| destination | migrants |
|---|---|
| İstanbul | 6070 |
| Mersin | 5725 |
| Ankara | 3485 |
| Hatay | 3207 |
| Osmaniye | 3086 |

## The oldest provinces

```python
import tuik

df = tuik.get("population_indicators", province="all", start=2025)
provinces = df[df["level"] == "province"]  # leave out the Türkiye row
print(provinces.nlargest(5, "median_age")[["province", "median_age"]])
```

| province | median_age |
|---|---|
| Sinop | 44.0 |
| Giresun | 43.5 |
| Kastamonu | 43.3 |
| Balıkesir | 42.7 |
| Artvin | 42.5 |

A median age of 44 means half the population is older than 44.

## A province map

Needs `pip install "tuik[geo]"`.

```python
import matplotlib.pyplot as plt
import tuik

migration = tuik.get("migration_summary", province="all", start=2025)
provinces = tuik.province_shapes().merge(migration)
provinces.plot("net_migration_rate", cmap="RdBu", legend=True, figsize=(12, 5))
plt.axis("off")
plt.show()
```

![Map of net internal migration rate by province](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

The code of the more detailed map in the picture: [net_migration_map.py](https://github.com/ardaggec17-byte/tuik/blob/main/examples/net_migration_map.py).

## The rank of a name over the years

```python
import tuik

df = tuik.get("baby_names", sex="female")
print(df[df["name"] == "Defne"][["year", "rank", "count"]])
```

| year | rank | count |
|---|---|---|
| 2022 | 3 | 6819 |
| 2023 | 3 | 6883 |
| 2024 | 1 | 7447 |
| 2025 | 2 | 7716 |

TÜİK publishes only the top 30 ranks. A name that is not in a year's list has no row for that year; it does not mean nobody was given the name.

## Download many tables into a folder

```python
import tuik

tuik.download(["births", "deaths", "marriages", "divorces"], "data", format="xlsx")
```

If it is interrupted, run the same line again; files already there are skipped.
