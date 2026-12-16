# Quick start

Three steps: find, download, save.

## 1. Find

Search in Turkish or English. Case and Turkish letters do not matter: `"egitim"` finds "eğitim" too.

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

Every result has a line of code you can copy. Matching [SDMX tables](sdmx.md), whose ids start with `DF_`, come after these.

## 2. Download

Give the id from the search to `tuik.get()`:

```python
df = tuik.get("education", start=2020, end=2024)
print(df.head())
```

| year | level | province | education | total | male | female |
|---|---|---|---|---|---|---|
| 2020 | country | Türkiye | total | 74910574 | 37472720 | 37437854 |
| 2020 | country | Türkiye | illiterate | 1914783 | 262501 | 1652282 |
| 2020 | country | Türkiye | literate_no_school | 7638845 | 3251226 | 4387619 |

Both `start` and `end` are included.

### Provinces

For datasets with province data, choose with `province`:

```python
tuik.get("population", province="all")  # every province
tuik.get("population", province="Antalya")  # one province
tuik.get("population", province=["Adana", 34])  # names or plate codes
```

!!! warning "Do not count totals twice"
    Many tables have a `total` row next to the groups. Leave it out before adding groups up: `df[df["education"] != "total"]`.

## 3. Save

Add `save=` to any call. The extension picks the file type:

```python
tuik.get("education", start=2020, end=2024, save="education.xlsx")
```

The Excel file has a second sheet, `Kaynak` ("source"), with the TÜİK source, the download date and a citation.

## Next

- [Every dataset and its columns](datasets.md)
- [Examples to copy](recipes.md): a chart, a map, joining two datasets
- [SDMX tables](sdmx.md): TÜİK's nearly 600 tables
