# SDMX tabloları

TÜİK, yaklaşık 600 tabloyu SDMX adlı bir servisle yayımlar: fiyatlar, işgücü, ulusal hesaplar, sanayi, dış ticaret, tarım, trafik, çevre ve daha fazlası. `tuik` bunların hepsini aynı `tuik.get()` ile indirir. Kimlikleri `DF_` ile başlar.

Önce ücretsiz bir [API anahtarı](api-key.md) almanız gerekir.

## Adım adım bir örnek

Yabancılara kaç konut satıldığını bulalım.

### Tabloyu bul

```python
import tuik

tuik.search("yabancılara konut")
```

Sonuçlar arasında `DF_YABANCILARA_SATIS_V3` var: "Yabancılara Yapılan Satış Sayıları (Türkiye)".

### İçine bak

`sdmx_info()` veriyi indirmeden tabloda ne olduğunu gösterir:

```python
tuik.sdmx_info("DF_YABANCILARA_SATIS_V3")
```

```text
DF_YABANCILARA_SATIS_V3 — Yabancılara Yapılan Satış Sayıları (Türkiye)
Data from 2013 to 2026
  gozlem_sikligi: Yıllık, Aylık
  adet_pay_orani: Adet, Pay
  istatistiksel_gosterge: İş Yeri Satış Sayıları, Konut Satış Sayıları
```

Yani tabloda yıllık ve aylık, adet ve pay, konut ve iş yeri satırları bir arada. Hangisini istediğinizi seçmeniz gerekir.

### İstediğin kısmı indir

Yukarıdaki adları `filters` içine yazın:

```python
df = tuik.get(
    "DF_YABANCILARA_SATIS_V3",
    filters={
        "gozlem_sikligi": "Yıllık",
        "adet_pay_orani": "Adet",
        "istatistiksel_gosterge": "Konut Satış Sayıları",
    },
    start=2020,
    end=2025,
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

Filtre yazmadan `tuik.get("DF_YABANCILARA_SATIS_V3")` derseniz tablonun tamamı gelir.

## Gelen tabloyu okumak

| Sütun | Anlamı |
|---|---|
| `period` | TÜİK'in yazdığı dönem: `2025`, `2025-03`, `2025-Q1` |
| `date` | Dönemin ilk günü; grafik çizerken işe yarar |
| `gun`, `cinsiyet`, … | Tablonun kırılımları. Her birinin yanında bir de `_code` sütunu olur |
| `is_total` | Satır, tablodaki başka satırların toplamıysa `True` |
| `value` | Değer |
| `status` | TÜİK'in notu: geçici, revize edilmiş, gizli gibi |

!!! warning "Toplamları iki kez saymayın"
    Satırları toplamadan önce toplam satırlarını çıkarın: `df[~df["is_total"]]`.

- Bütün tabloda tek değeri olan kırılımlar sütun olmaz; `df.attrs["constant"]` içindedir. Ölçü birimi de çoğu zaman oradadır.
- Boş bir değerin `status` sütununda "Gizli veri" yazıyorsa, TÜİK o sayıyı kişi ya da firmaları korumak için yayımlamamıştır. Sıfır demek değildir.
- Toplamlar indirirken kontrol edilir: TÜİK'in kendi rakamlarında parçalarının toplamından farklı bir toplam varsa `TuikDataWarning` onu bildirir. Endeks ve oran tabloları kontrol edilmez.
- `sdmx_info()` ayrıca her kategoriyi kodu ve etiketiyle listeleyen bir tablo döndürür; hangilerinin toplam sayıldığı da yazar.

## Filtreler

- Anahtar olarak sütun adını (Türkçe ya da İngilizce) ya da SDMX kimliğini yazabilirsiniz.
- Değer olarak etiketi ya da kodu yazın; birden fazlası için liste verin: `{"cinsiyet": ["Erkek", "Kadın"]}`.
- Yanlış yazılmış bir ad, hiçbir şey indirilmeden hata verir ve benzerlerini önerir.

`start="2024-04"` gibi bir ay yazılabilir; `"2024-Q2"` biçimi kabul edilmez.

## İngilizce etiketler

```python
tuik.get("DF_YABANCILARA_SATIS_V3", lang="en")
```

Etiketler ve sütun adları İngilizce gelir (`gozlem_sikligi` yerine `frequency_of_observation`). Kodlar ve değerler aynıdır.

## İndirme süresi ve önbellek

Tablolar TÜİK'ten sizin anahtarınızla iner ve 7 gün saklanır. Birkaç tablo çok büyüktür ve dakikalar sürebilir; `tuik` bunu baştan söyler. Yeniden indirmek için `refresh=True` kullanın.

TÜİK'in listesindeki birkaç tabloda henüz veri yok; `search()` bunları işaretler.
