# Questions

## I get `module 'tuik' has no attribute ...`

An older version is installed. Run `pip install -U tuik`, then restart Python (in Spyder or Jupyter, the kernel).

## What does `TuikAuthError` mean

The data you asked for needs a TÜİK API key, and the key was not found or not accepted. Follow the steps on the [API key](api-key.md) page. If you have just set the key, close Python, Spyder or Jupyter completely and open it again.

Only `inflation`, `unemployment` and the `DF_` tables need a key.

## Why does a download take long

TÜİK's SDMX service can stop answering when requests follow each other too quickly, so `tuik` waits 12.5 seconds between requests to it. Large tables also take time to transfer.

- Download only what you need with `filters=`, `start=` and `end=`.
- Asking for the same table again within 7 days uses the copy on your computer, with no waiting.
- Long downloads show a progress bar. `progress=False` hides it for a `DF_` table; the environment variable `TUIK_PROGRESS=0` turns it off everywhere.

## Are the numbers the same as on TÜİK's site

`tuik` does not change or round values. If you see a difference, check:

- **Cache:** TÜİK may have published new data. Download again with `refresh=True`.
- **Revisions:** TÜİK can change old values later. For `DF_` tables, [`revisions()`](checks.md) lists them.
- **Definitions:** two tables with similar names may measure a different population or age group.

If that does not explain it, [tell us](https://github.com/ardaggec17-byte/tuik/issues).

## What is a `TuikDataWarning`

Something in TÜİK's own data is inconsistent, for example a total that does not equal the sum of its parts. You still get the table and no value is changed. Take care with the year or row the warning names.

## I cannot find the data I want

- Try a shorter, more general word: "house sales" instead of "house sales statistics".
- `tuik.update_catalog()` gets TÜİK's latest list of tables (needs an API key).
- Some Excel tables on TÜİK's portal are not in its SDMX service; `tuik` cannot reach those.

## Does it work offline

For tables you have downloaded before, yes. If TÜİK cannot be reached, an older copy is returned with a warning.

On Windows the copies are under `%LOCALAPPDATA%\tuik\Cache`. `tuik.clear_cache()` deletes all of them, including the revision records. Set the `TUIK_CACHE_DIR` environment variable to move them.

## My CSV file looks wrong

The default CSV is written for Turkish Excel: `;` as the separator and a decimal comma. For Excel in English, R or most other programs, add `csv_format="international"`.

## Can I use the data in my thesis or paper

Yes. TÜİK allows reuse of its published data as long as the source is cited. `tuik.cite(df)` writes a ready citation; see [Data notes and citing](notes.md).
