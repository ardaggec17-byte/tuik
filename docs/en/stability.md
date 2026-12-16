# What will not change

From version 1.0, code you write with `tuik` keeps working in every later 1.x version. Upgrading from 1.0 to 1.5 is safe; only a new first number, such as 2.0, can break your code.

## What the promise covers

- **Functions** in the [function list](reference.md), and the names of their arguments
- **Dataset ids**, such as `births` and `inflation`
- **Columns** of the ready datasets, and category names such as `never_married` and `country`
- **The fixed columns of `DF_` tables:** `period`, `date`, `is_total`, `value` and `status`
- **Errors and warnings**, such as `TuikAuthError`
- **The source** in `df.attrs`: `source`, `source_url`, `retrieved_at` and `tuik_version`
- **Environment variables:** `TUIK_API_KEY`, `TUIK_CACHE_DIR` and `TUIK_PROGRESS`

## What can change

- **The numbers.** TÜİK revises its data and adds new periods. `tuik` returns what TÜİK publishes today; to keep a copy, use `save=`.
- **`DF_` tables.** TÜİK decides their ids, categories and other columns, and can change or remove them.
- **New things.** A minor version can add a function, an argument, a dataset, or a column to a table. Pick columns by name, not by position.
- **The order of arguments.** Write their names: `tuik.births(province="Ankara")`.
- **Printed text**, the wording of messages, the files in the cache, and every module or name that is not in the function list.

## How something is removed

1. A minor version marks it as deprecated. It still works, and shows a `FutureWarning` that says what to use instead.
2. It stays for **at least 6 months**.
3. It is removed only in a version with a new first number, and the [changelog](changelog.md) says so.

There is one exception. If TÜİK stops publishing a dataset or changes what it contains, `tuik` cannot keep it as it was. The changelog then explains what happened.

## Python versions

An old Python version is dropped only after Python itself has stopped supporting it. That can happen in a minor version; `pip` then keeps giving you the last `tuik` that works with your Python.
