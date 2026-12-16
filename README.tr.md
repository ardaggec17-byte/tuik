# tuik

Türkçe | [English](https://github.com/ardaggec17-byte/tuik/blob/main/README.md)

Türkiye'nin resmî istatistikleri, tek satır Python ile düzenli pandas tabloları olarak. `tuik`, verileri TÜİK'ten (Türkiye İstatistik Kurumu) indirir, kontrol eder ve İngilizce sütun adlarıyla temiz bir `DataFrame` döndürür; analize ya da Excel, Stata, SPSS'e kaydetmeye hazır.

```python
import tuik

tuik.search("nüfus")  # veri setini bul
df = tuik.get("population", province="all", start=2020)  # indir
```

**[Belgeler](https://ardaggec17-byte.github.io/tuik/tr/)** · [Hızlı başlangıç](https://ardaggec17-byte.github.io/tuik/tr/quickstart/) · [Örnekler](https://ardaggec17-byte.github.io/tuik/tr/recipes/) · [Veri setleri](https://ardaggec17-byte.github.io/tuik/tr/datasets/) · [Sık sorulanlar](https://ardaggec17-byte.github.io/tuik/tr/faq/)

> Bu proje resmî değildir. TÜİK ile ilgisi veya bağlantısı yoktur; TÜİK tarafından desteklenmemekte ya da onaylanmamaktadır.

[![PyPI](https://img.shields.io/pypi/v/tuik)](https://pypi.org/project/tuik/)
[![Python versions](https://img.shields.io/pypi/pyversions/tuik)](https://pypi.org/project/tuik/)
[![CI](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml)
[![Live service check](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml)

![İllere göre net iç göç hızı](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

## Kurulum

```bash
pip install tuik
```

Python 3.10 veya üstü gerekir. Excel dosyaları için `pip install "tuik[excel]"` yazın; SPSS, Parquet ve haritaların [ayrı ekleri](https://ardaggec17-byte.github.io/tuik/tr/install/) vardır. Pakete hiçbir TÜİK istatistiği gömülü değildir: veri, istediğinizde TÜİK'ten indirilir ve bilgisayarınızda önbelleğe alınır.

## Neler var

- **31 hazır veri seti:** nüfus, göç, doğum, ölüm, evlenme, isimler, eğitim, konut, enflasyon ve işsizlik. Çoğu il düzeyinde. [Liste ve sütunlar](https://ardaggec17-byte.github.io/tuik/tr/datasets/)
- **TÜİK'in yaklaşık 600 SDMX tablosu:** fiyatlar, işgücü, ulusal hesaplar, dış ticaret, tarım, trafik, çevre ve daha fazlası. [Nasıl kullanılır](https://ardaggec17-byte.github.io/tuik/tr/sdmx/)
- **Veri kontrolü:** toplamı tutmayan satırlar, boş değerler ve TÜİK'in sonradan değiştirdiği sayılar. [Ayrıntısı](https://ardaggec17-byte.github.io/tuik/tr/checks/)
- **Kaynağıyla kaydetme:** `.xlsx`, `.csv`, `.dta`, `.sav` ve `.parquet`.

## Örnek

Türkçe ya da İngilizce arayın; her sonucun sonunda kopyalayabileceğiniz bir kod satırı vardır. Tabloyu dosyaya da yazmak için `save=` ekleyin:

```python
tuik.search("eğitim")
df = tuik.get("education", start=2020, end=2024, save="egitim.xlsx")
```

| year | level | province | education | total | male | female |
|---|---|---|---|---|---|---|
| 2020 | country | Türkiye | total | 74910574 | 37472720 | 37437854 |
| 2020 | country | Türkiye | illiterate | 1914783 | 262501 | 1652282 |
| 2020 | country | Türkiye | literate_no_school | 7638845 | 3251226 | 4387619 |
| … | | | | | | |

SDMX tabloları da aynı şekilde çalışır; kimlikleri `DF_` ile başlar:

```python
tuik.search("yabancılara konut")
tuik.sdmx_info("DF_YABANCILARA_SATIS_V3")  # tabloda ne var
df = tuik.get("DF_YABANCILARA_SATIS_V3", start=2020)
```

## API anahtarı

`inflation`, `unemployment` ve `DF_` tabloları için TÜİK'ten ücretsiz, kişisel bir API anahtarı gerekir. Diğer bütün veri setleri anahtarsız çalışır.

1. [veriportali.tuik.gov.tr](https://veriportali.tuik.gov.tr) adresinde hesap açın ve giriş yapın.
2. "Kullanıcı Bilgileri" sayfasında telefonunuzu SMS ile doğrulayın ve API anahtarı üretin.
3. Anahtarı `TUIK_API_KEY` ortam değişkenine koyun ve Python'u yeniden başlatın.

[Windows, macOS, Linux ve Colab için komutlar](https://ardaggec17-byte.github.io/tuik/tr/api-key/). Anahtarınızı paylaştığınız koda yazmayın.

## Atıf

**Verinin kaynağı olarak TÜİK'i mutlaka belirtin.** TÜİK'in [yasal uyarısı](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari), kaynak gösterilmek şartıyla yayımlanan verilerin izin almadan kullanılmasına olanak tanır. `tuik.cite(df)` hazır bir atıf yazar. Bu pakete de atıf yapmanız memnuniyetle karşılanır; bkz. [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## Lisans

MIT, bkz. [LICENSE](https://github.com/ardaggec17-byte/tuik/blob/main/LICENSE). [Değişiklikler](https://github.com/ardaggec17-byte/tuik/blob/main/CHANGELOG.md) · [Sorun bildir](https://github.com/ardaggec17-byte/tuik/issues)
