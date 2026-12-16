# Kalite, revizyon, toplu indirme

Bu sayfadaki `quality()` ve `revisions()` yalnızca `DF_` ile başlayan [SDMX tablolarında](sdmx.md) çalışır.

## Tabloda bir sorun var mı

```python
rapor = tuik.quality("DF_YABANCILARA_SATIS_V3")
```

```text
DF_YABANCILARA_SATIS_V3 — Yabancılara Yapılan Satış Sayıları (Türkiye)
  716 rows, 8 series, 2013 to 2026-10
  nothing missing or inconsistent found
```

Bir şey bulursa her bulgu için bir satır döndürür. `check` sütunu bulgunun türüdür:

| `check` | Anlamı |
|---|---|
| `total` | Bir toplam, parçalarının toplamından farklı. Parçaların toplamı `expected` sütununda |
| `missing` | Değer boş yayımlanmış. TÜİK neden verdiyse `detail` sütununda |
| `gap` | Bir seri, diğerlerinde olan bir dönemi atlamış |
| `ends_early` | Bir seri tablodan önce bitmiş |

Bulgu her zaman hata demek değildir. TÜİK gizli değerleri bilerek boş bırakır, eski serileri de bilerek sonlandırır. Sayıların özeti `rapor.attrs["summary"]` içindedir.

## TÜİK neyi sonradan değiştirdi

TÜİK yayımladığı sayıları sonradan güncelleyebilir. `revisions()` bunları eski ve yeni haliyle listeler:

```python
degisen = tuik.revisions("DF_YABANCILARA_SATIS_V3")
```

İlk çağrı yalnızca bir kopya saklar; karşılaştırma bundan sonra başlar. İzlemek istediğiniz tablolar için bir kez çağırın, sonra ara ara yeniden çalıştırın. Siz sormasanız da `tuik.get()` yeni bir indirmede eski değerler değişmişse uyarır.

!!! note
    Karşılaştırma bilgisayarınızdaki kopyayla yapılır. Siz tabloyu ilk kez indirmeden önceki değişiklikler görünmez. `tuik.clear_cache()` bu kayıtları da siler.

## Birçok tabloyu birden indirmek

```python
sonuc = tuik.download(["births", "DF_YABANCILARA_SATIS_V3"], "veri")
```

Her tablo `veri` klasörüne ayrı bir dosya olarak yazılır. Hazır veri setleri ve `DF_` tabloları aynı listede olabilir.

- Dosya türü: `format="csv"` (varsayılan), `"xlsx"`, `"dta"`, `"sav"`, `"parquet"`.
- Var olan dosyalar atlanır. Yarıda kalırsa aynı satırı yeniden çalıştırın.
- Bir tablo inmezse diğerleri devam eder; `sonuc` her tablonun durumunu gösterir.

## Tablo listesini güncellemek

```python
yeni = tuik.update_catalog()
```

TÜİK'in güncel tablo listesini alır; yeni, kaldırılan ve güncellenen tabloları döndürür. `search()` ve `get()` bundan sonra yeni listeyi kullanır. Paketi güncellemeniz gerekmez.
