# Install

```bash
pip install tuik
```

Python 3.10 or newer. The package holds no TÜİK data: data is downloaded from TÜİK the first time you ask for it and kept on your computer.

## For Excel, SPSS and maps

Some features need an extra package. The most useful one for most people:

```bash
pip install "tuik[excel]"
```

| Extra | Needed for |
|---|---|
| `tuik[excel]` | `save="file.xlsx"` |
| `tuik[spss]` | `save="file.sav"` |
| `tuik[parquet]` | `save="file.parquet"` |
| `tuik[geo]` | maps with `tuik.province_shapes()` |

`.csv` and Stata (`.dta`) need nothing extra. You can install several at once: `pip install "tuik[excel,geo]"`.

## Spyder, Jupyter and Colab

=== "Spyder"

    Install from a terminal with the Python that Spyder uses, then restart the kernel:

    ```bash
    python -m pip install -U tuik
    ```

    Running a file with F5 shows only what is printed. Use `print(df)`, or open the table in the Variable Explorer.

=== "Jupyter"

    In a cell:

    ```text
    %pip install -U tuik
    ```

    Then restart the kernel.

=== "Google Colab"

    In a cell:

    ```text
    %pip install -U tuik
    ```

    Colab's cache goes away with the session; keep the tables you need with `save=`.

## Checking your version

```python
import tuik

print(tuik.__version__)
```

To upgrade: `pip install -U tuik`.
