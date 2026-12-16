# tuik

**TÜİK verilerini Python'da tek satırla indirin.**

`tuik`; nüfus, göç, doğum, isim, eğitim, enflasyon, işsizlik ve daha fazlasını Türkiye İstatistik Kurumu'ndan indirir, kontrol eder ve temiz bir pandas tablosu olarak verir. Excel dosyası indirmek, birleştirilmiş hücreleri ayıklamak gerekmez.

```python
import tuik

tuik.search("nüfus")  # veri setini bul
df = tuik.get("population", province="all", start=2020)  # indir
```

[Hızlı başlangıç](quickstart.md){ .md-button .md-button--primary }
[Örnekler](recipes.md){ .md-button }

![İllere göre net iç göç hızı haritası](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

## Neler var

- **31 hazır veri seti:** nüfus, göç, doğum, ölüm, evlenme, isimler, eğitim, konut, enflasyon, işsizlik. Çoğu il düzeyinde. [Listesi](datasets.md)
- **TÜİK'in yaklaşık 600 SDMX tablosu:** fiyatlar, işgücü, dış ticaret, tarım, trafik, çevre. [Nasıl kullanılır](sdmx.md)
- **Veri kontrolü:** toplamı tutmayan satırlar, boş değerler, TÜİK'in sonradan değiştirdiği sayılar. [Ayrıntısı](checks.md)
- **Kaydetme:** Excel, CSV, Stata, SPSS ve Parquet. Kaynak bilgisi de yazılır.

## Nereden başlamalı

| Ne istiyorsunuz | Sayfa |
|---|---|
| İlk kez kullanıyorum | [Kurulum](install.md), sonra [Hızlı başlangıç](quickstart.md) |
| Hazır kod arıyorum | [Örnekler](recipes.md) |
| Enflasyon, işsizlik ya da bir `DF_` tablosu lazım | [API anahtarı](api-key.md) (ücretsiz) |
| Bir şey çalışmadı | [Sık sorulanlar](faq.md) |
| Tezde kaynak göstereceğim | [Atıf](notes.md) |

!!! note "Resmî değildir"
    Bu proje TÜİK'e bağlı değildir; TÜİK tarafından desteklenmez ya da onaylanmaz. Verinin kaynağı TÜİK'tir, yayınlarınızda TÜİK'i kaynak gösterin.
