# Hızlı başlangıç

Üç adım: bul, indir, kaydet.

## 1. Bul

Türkçe ya da İngilizce arayın. Büyük-küçük harf ve Türkçe karakter fark etmez: `"egitim"` de "eğitim"i bulur.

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

Her sonucun altında kopyalayabileceğiniz bir kod satırı vardır. Bunların ardından varsa `DF_` ile başlayan [SDMX tabloları](sdmx.md) gelir.

## 2. İndir

Aramada gördüğünüz adı `tuik.get()`'e verin:

```python
df = tuik.get("education", start=2020, end=2024)
print(df.head())
```

| year | level | province | education | total | male | female |
|---|---|---|---|---|---|---|
| 2020 | country | Türkiye | total | 74910574 | 37472720 | 37437854 |
| 2020 | country | Türkiye | illiterate | 1914783 | 262501 | 1652282 |
| 2020 | country | Türkiye | literate_no_school | 7638845 | 3251226 | 4387619 |

`start` ve `end` yıllarının ikisi de tabloya girer.

### İller

İl düzeyi olan veri setlerinde `province` ile seçin:

```python
tuik.get("population", province="all")  # bütün iller
tuik.get("population", province="Antalya")  # tek il
tuik.get("population", province=["Adana", 34])  # ad ya da plaka kodu
```

!!! warning "Toplamları iki kez saymayın"
    Birçok tabloda alt gruplarla birlikte bir de `total` satırı vardır. Grupları toplamadan önce onu çıkarın: `df[df["education"] != "total"]`.

## 3. Kaydet

Herhangi bir çağrıya `save=` ekleyin. Dosya türü uzantıdan anlaşılır:

```python
tuik.get("education", start=2020, end=2024, save="egitim.xlsx")
```

Excel dosyasında `Kaynak` adlı ikinci bir sayfa olur: TÜİK kaynağı, indirme tarihi ve atıf bilgisi.

## Sonra ne var

- [Bütün veri setleri ve sütunları](datasets.md)
- [Hazır örnekler](recipes.md): grafik, harita, iki veri setini birleştirme
- [SDMX tabloları](sdmx.md): TÜİK'in yaklaşık 600 tablosu
