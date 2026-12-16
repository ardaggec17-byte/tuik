# SDMX tables

TÜİK publishes nearly 600 tables through a service called SDMX: prices, labour, national accounts, industry, trade, agriculture, traffic, environment and more. `tuik` downloads any of them with the same `tuik.get()`. Their ids start with `DF_`.

You need a free [API key](api-key.md) first.

## A worked example

How many homes were sold to foreigners?

### Find the table

```python
import tuik

tuik.search("sales to foreigners")
```

Among the results is `DF_YABANCILARA_SATIS_V3`: "Sales to Foreigners (Türkiye)".

### Look inside

`sdmx_info()` shows what a table holds without downloading its data:

```python
tuik.sdmx_info("DF_YABANCILARA_SATIS_V3", lang="en")
```

```text
DF_YABANCILARA_SATIS_V3 — Sales to Foreigners (Türkiye)
Data from 2013 to 2026
  frequency_of_observation: Annual, Monthly
  unit_share_ratio: Quantity, Share
  statistical_indicator: Number of Commercial Property Sales, Number of House Sales
```

So the table mixes annual and monthly rows, quantities and shares, homes and commercial property. You have to choose.

### Download the part you want

Write the names above in `filters`:

```python
df = tuik.get(
    "DF_YABANCILARA_SATIS_V3",
    filters={
        "frequency_of_observation": "Annual",
        "unit_share_ratio": "Quantity",
        "statistical_indicator": "Number of House Sales",
    },
    start=2020,
    end=2025,
    lang="en",
)
print(df[["period", "value"]])
```

| period | value |
|---|---|
| 2020 | 44167 |
| 2021 | 63449 |
| 2022 | 72342 |
| 2023 | 37497 |
| 2024 | 25677 |
| 2025 | 22980 |

Without `filters`, `tuik.get("DF_YABANCILARA_SATIS_V3", lang="en")` downloads the whole table.

## Reading the table

| Column | Meaning |
|---|---|
| `period` | The period as TÜİK writes it: `2025`, `2025-03`, `2025-Q1` |
| `date` | The first day of the period; handy for charts |
| `sex`, `day`, … | The table's breakdowns. Each has a `_code` column next to it |
| `is_total` | `True` when the row is a total of other rows in the table |
| `value` | The value |
| `status` | TÜİK's note: provisional, revised, confidential and so on |

!!! warning "Do not count totals twice"
    Leave the totals out before adding rows up: `df[~df["is_total"]]`.

- A breakdown with a single value in the whole table is not a column; it is in `df.attrs["constant"]`. The unit of measure is often there.
- When an empty value is marked confidential in `status`, TÜİK withheld the number to protect people or firms. It does not mean zero.
- Totals are checked on download: a `TuikDataWarning` names any that differ from the sum of their parts in TÜİK's own figures. Index and rate tables are not checked.
- `sdmx_info()` also returns a table with every category, its code and label, and whether it counts as a total.

## Filters

- Keys can be column names (Turkish or English) or SDMX ids.
- Values can be labels or codes; give a list for several: `{"sex": ["Male", "Female"]}`.
- A misspelt name raises an error with suggestions before anything is downloaded.

`start="2024-04"` works for a month; `"2024-Q2"` is not accepted.

## Language

Without `lang="en"`, labels and column names are in Turkish, as TÜİK publishes them:

```python
tuik.get("DF_YABANCILARA_SATIS_V3")
```

Columns are then called `gozlem_sikligi` instead of `frequency_of_observation`. Codes and values are the same in both.

## Download time and cache

Tables come from TÜİK with your own key and are kept for 7 days. A few are very large and can take minutes; `tuik` says so first. Use `refresh=True` to download again.

A few tables on TÜİK's list have no data yet; `search()` marks them.
