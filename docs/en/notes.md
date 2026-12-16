# Data notes and citing

- Before 2007 only census years exist (1927, 1935, 1940, …, 1990, 2000); from 2007 the data is annual. Missing years are not filled in.
- Provinces are historical: 62 in 1927, 73 in 1990, 81 from 2000. Old names are mapped to today's provinces (İçel to Mersin); abolished units keep TÜİK's name with an empty `province_code`.
- TÜİK's own figures are inconsistent in a few places (for example Amasya in 1960). `tuik` does not correct or hide them; it warns with `TuikDataWarning` when a check fails. A change in TÜİK's service raises `TuikResponseError`.
- Errors and warnings can be imported from `tuik`: `TuikError` (base), `TuikConnectionError`, `TuikResponseError`, `TuikAuthError`, `ProvinceNotFoundError`, `TuikDataWarning`.

## Where a number comes from

Every table carries its source in `df.attrs` (`source`, `source_url`, `retrieved_at`, `tuik_version`). pandas `merge` and `concat` drop these, so call `tuik.cite(df)` on the table `tuik` returned, not on a merged one.

## Citing

**Always credit TÜİK as the source of the data.** TÜİK's [legal notice](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari) allows reuse of its published data without permission, provided the source is cited. Citing this package as well is appreciated.

```python
tuik.cite(df)  # TÜİK source and download date of a result, plus the package
```

See also [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## Names that changed in 1.0

Code written for 0.9 or earlier may need these changes:

| Where | Before | Now |
|---|---|---|
| `provinces` | `code`, `name`, `name_upper` | `province_code`, `province`, `province_upper` |
| `international_migration_by_country` | `citizenship` | `country` |
| `age_dependency` | `male_0_14`, `female_0_14`, `share_0_14` (and the other age groups) | `age_0_14_male`, `age_0_14_female`, `age_0_14_pct` |
| `sdmx_table()`, `sdmx_info()`, `quality()`, `revisions()` | `dataflow=` | `table=` |
| removed functions | `datasets()`, `dataset()` | `search()`, `get()` |
