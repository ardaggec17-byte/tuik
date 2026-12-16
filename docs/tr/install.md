# Kurulum

```bash
pip install tuik
```

Python 3.10 ya da üstü gerekir. Pakette TÜİK verisi yoktur: veri, ilk istediğinizde TÜİK'ten indirilir ve bilgisayarınızda saklanır.

## Excel, SPSS ve harita için

Bazı özellikler ek bir paket ister. Öğrenciler için en pratik olanı:

```bash
pip install "tuik[excel]"
```

| Ek | Ne için |
|---|---|
| `tuik[excel]` | `save="dosya.xlsx"` |
| `tuik[spss]` | `save="dosya.sav"` |
| `tuik[parquet]` | `save="dosya.parquet"` |
| `tuik[geo]` | `tuik.province_shapes()` ile haritalar |

`.csv` ve Stata (`.dta`) için ek gerekmez. Birden fazlasını birlikte kurabilirsiniz: `pip install "tuik[excel,geo]"`.

## Spyder, Jupyter ve Colab

=== "Spyder"

    Spyder'ın kullandığı Python ile bir terminalden kurun, sonra çekirdeği yeniden başlatın:

    ```bash
    python -m pip install -U tuik
    ```

    Dosyayı F5 ile çalıştırınca yalnızca yazdırılanlar görünür. `print(df)` kullanın ya da tabloyu Variable Explorer'da açın.

=== "Jupyter"

    Bir hücrede:

    ```text
    %pip install -U tuik
    ```

    Ardından çekirdeği yeniden başlatın.

=== "Google Colab"

    Bir hücrede:

    ```text
    %pip install -U tuik
    ```

    Colab'ın önbelleği oturumla birlikte silinir; kalıcı olsun istediğiniz tabloları `save=` ile kaydedin.

## Sürümü kontrol etmek

```python
import tuik

print(tuik.__version__)
```

Yeni sürüme geçmek için: `pip install -U tuik`.
