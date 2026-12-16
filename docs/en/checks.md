# Quality, revisions, bulk download

`quality()` and `revisions()` on this page work only with [SDMX tables](sdmx.md), whose ids start with `DF_`.

## Is something wrong in a table

```python
report = tuik.quality("DF_YABANCILARA_SATIS_V3")
```

```text
DF_YABANCILARA_SATIS_V3 — Yabancılara Yapılan Satış Sayıları (Türkiye)
  716 rows, 8 series, 2013 to 2026-10
  nothing missing or inconsistent found
```

When it finds something, it returns one row per finding. The `check` column is the kind:

| `check` | Meaning |
|---|---|
| `total` | A total differs from the sum of its parts. The sum is in `expected` |
| `missing` | A value was published empty. TÜİK's reason, if it gave one, is in `detail` |
| `gap` | A series skips a period that others have |
| `ends_early` | A series stops before the table does |

A finding is not always an error. TÜİK leaves confidential values empty and ends old series on purpose. The counts are in `report.attrs["summary"]`.

## What did TÜİK change later

TÜİK can update numbers after publishing them. `revisions()` lists them with the old and new values:

```python
changed = tuik.revisions("DF_YABANCILARA_SATIS_V3")
```

The first call only keeps a copy; comparing starts after that. Call it once for the tables you follow, then run it again now and then. Even if you do not ask, `tuik.get()` warns when a new download changes old values.

!!! note
    The comparison is with the copy on your computer. Changes made before your first download cannot be seen. `tuik.clear_cache()` deletes these records too.

## Download many tables

```python
result = tuik.download(["births", "DF_YABANCILARA_SATIS_V3"], "data")
```

Each table becomes its own file in the `data` folder. Ready datasets and `DF_` tables can be in the same list.

- File type: `format="csv"` (default), `"xlsx"`, `"dta"`, `"sav"`, `"parquet"`.
- Files already there are skipped. If it is interrupted, run the same line again.
- If one table fails, the others continue; `result` has the status of each.

## Update the list of tables

```python
new = tuik.update_catalog()
```

Gets TÜİK's current list of tables and returns what is new, removed or updated. `search()` and `get()` use it from then on. You do not need to upgrade the package.
