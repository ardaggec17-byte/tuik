# tuik

Türkçe | [English](https://github.com/ardaggec17-byte/tuik/blob/main/README.md)

Türkiye'nin resmî istatistikleri, tek satır Python ile düzenli pandas tabloları olarak. `tuik`; nüfus, göç, doğum, ölüm, evlenme, isim, eğitim, konut, enflasyon ve işsizlik verilerini, ayrıca SDMX servisindeki yaklaşık 600 tablodan herhangi birini TÜİK'ten (Türkiye İstatistik Kurumu) indirir, kontrol eder ve İngilizce sütun adlarıyla temiz bir `DataFrame` döndürür; analize ya da Excel, Stata, SPSS'e kaydetmeye hazır.

```python
import tuik

tuik.search("nüfus")  # veri setini bul
df = tuik.get("population", province="all", start=2020)  # indir
```

**İçindekiler:** [Kurulum](#kurulum) · [Hızlı başlangıç](#hızlı-başlangıç) · [Veri setleri](#veri-setleri) · [Ortak argümanlar](#bütün-veri-setlerinde-ortak-argümanlar) · [Konulara göre](#konulara-göre-veri-setleri) · [SDMX tabloları](#sdmx-tabloları) · [API anahtarı](#api-anahtarı) · [Kullanım notları](#kullanım-notları) · [Atıf](#atıf)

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

Python 3.10 veya üstü gerekir. Pakete hiçbir TÜİK istatistiği gömülü değildir: veri, ilk istediğinizde TÜİK'ten indirilir ve bilgisayarınızda önbelleğe alınır.

İsteğe bağlı ekler, yalnızca onları gerektiren özellikler için:

| Ek | Kurulum | Ne için |
|---|---|---|
| `excel` | `pip install "tuik[excel]"` | `save="dosya.xlsx"` |
| `spss` | `pip install "tuik[spss]"` | `save="dosya.sav"` (`.csv` ve `.dta` için ek paket gerekmez) |
| `parquet` | `pip install "tuik[parquet]"` | `save="dosya.parquet"` |
| `geo` | `pip install "tuik[geo]"` | `tuik.province_shapes()` (haritalar) |

## Hızlı başlangıç

Üç adım: veri setini bul, indir, kaydet.

**1. Bul.** Türkçe ya da İngilizce arayın; büyük-küçük harf ve Türkçe karakter fark etmez ("egitim" de "eğitim"i bulur):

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

Her sonucun sonunda kopyalayıp çalıştırabileceğiniz bir kod satırı vardır. Metin vermeden `tuik.search()` bütün veri setlerini konulara göre listeler.

**2. İndir.** `tuik.get()`, arama sonucundaki kimliği alır:

```python
df = tuik.get("education", start=2020, end=2024)
```

| year | level | province | education | total | male | female | male_pct | female_pct |
|---|---|---|---|---|---|---|---|---|
| 2020 | country | Türkiye | total | 74910574 | 37472720 | 37437854 | | |
| 2020 | country | Türkiye | illiterate | 1914783 | 262501 | 1652282 | 0.7 | 4.5 |
| 2020 | country | Türkiye | literate_no_school | 7638845 | 3251226 | 4387619 | 8.8 | 11.8 |
| … | | | | | | | | |

Her yıl ve kategori için bir satır, İngilizce sütun adları, sayılar sayı olarak. Bütün iller için `province="all"` ekleyin.

**3. Kaydet.** Herhangi bir çağrıya `save=` ekleyin; dosya türü uzantıdan anlaşılır:

```python
df = tuik.get("education", start=2020, end=2024, save="egitim.xlsx")
```

```text
Saved: C:\Users\siz\egitim.xlsx
```

Tablo yine döndürülür. Excel dosyasına ikinci bir sayfa, `Kaynak`, eklenir: TÜİK kaynağı, indirme tarihi ve atıf bilgisi. Diğer biçimlerde kaynak, dosya yolunun altına yazılır.

## Veri setleri

Aşağıdaki her veri seti `tuik.get("<kimlik>")` ile çalışır. Tablo, paketin kataloğundan üretilir.

<!-- catalog:start -->
| id | Veri | Sıklık | Düzey | Yıllar |
|---|---|---|---|---|
| `population` | Cinsiyete göre nüfus | yıllık | Türkiye, il | 1927 – 2025 |
| `population_by_age` | Yaş grubuna göre nüfus | yıllık | Türkiye | 1935 – 2025 |
| `population_indicators` | Nüfus artış hızı, yoğunluk ve ortanca yaş | yıllık | Türkiye, il | 1935 – 2025 |
| `age_dependency` | Yaş bağımlılık oranı | yıllık | Türkiye, il | 1935 – 2025 |
| `marital_status` | Medeni durum | yıllık | Türkiye, il | 1935 – 2025 |
| `households` | Hanehalkı sayısı ve büyüklüğü | yıllık | Türkiye, il | 2008 – 2025 |
| `foreign_population` | Yabancı nüfus | yıllık | Türkiye, il | 2008 – 2025 |
| `births` | Doğum ve doğurganlık | yıllık | Türkiye, il | 2009 – 2025 |
| `deaths` | Ölüm ve bebek ölümleri | yıllık | Türkiye, il | 2009 – 2025 |
| `marriages` | Evlenme | yıllık | Türkiye, il | 2010 – 2025 |
| `divorces` | Boşanma | yıllık | Türkiye, il | 2001 – 2025 |
| `migration` | İller arası göç (nereden nereye) | yıllık | il | 2008 – 2025 |
| `migration_summary` | İl bazında göç özeti (giden, gelen, net göç) | yıllık | Türkiye, il | 2008 – 2025 |
| `migration_reasons` | Göç etme nedenleri | yıllık | Türkiye, il | 2018 – 2025 |
| `international_migration` | İl düzeyinde uluslararası göç | yıllık | Türkiye, il | 2016 – 2024 |
| `baby_names` | En çok verilen bebek isimleri | yıllık | Türkiye, il | 2018 – 2025 |
| `common_names` | En çok kullanılan isimler | yıllık | Türkiye, il | 2018 – 2025 |
| `common_surnames` | En çok kullanılan soyisimler | yıllık | Türkiye, il | 2018 – 2025 |
| `inflation` | Aylık enflasyon (TÜFE) | aylık | Türkiye | 2005-01 – 2026-11 |
| `unemployment` | Aylık işsizlik ve istihdam | aylık | Türkiye | 2005-01 – 2026-10 |
| `education` | Eğitim durumu (6 ve üstü yaş) | yıllık | Türkiye, il | 2008 – 2025 |
| `place_of_birth` | Doğum yerine göre nüfus | yıllık | Türkiye, il | 2014 – 2025 |
| `citizenship` | Uyruğa göre yabancı nüfus | yıllık | Türkiye, il | 2012 – 2025 |
| `foreign_born_population` | Yurt dışında doğan nüfus | yıllık | Türkiye | 2014 – 2025 |
| `international_migration_by_country` | Vatandaşlık ülkesine göre uluslararası göç | yıllık | Türkiye | 2016 – 2024 |
| `migration_reasons_by_education` | Eğitim durumuna göre göç etme nedenleri | yıllık | Türkiye | 2018 – 2024 |
| `migration_reasons_by_age` | Yaş grubuna göre göç etme nedenleri | yıllık | Türkiye | 2018 – 2024 |
| `household_size` | Hanehalkı büyüklüğüne göre hanehalkı sayısı | yıllık | Türkiye, il | 2012 – 2025 |
| `dwellings` | Konut özellikleri (mülkiyet, oda, ısınma, yakıt) | yıllık | Türkiye, il | 2021 |
| `dwelling_facilities` | Konuttaki kolaylıklar (su, tuvalet, banyo) | yıllık | Türkiye, il | 2021 |
| `buildings` | Bina özellikleri (inşa yılı, kat sayısı) | yıllık | Türkiye, il | 2021 |
<!-- catalog:end -->

## Bütün veri setlerinde ortak argümanlar

`tuik.get("<kimlik>", ...)` ile de, fonksiyonu doğrudan çağırarak da (`tuik.population(...)`) her veri seti aynı birkaç argümanı alır.

| Argüman | Ne yapar | Örnek |
|---|---|---|
| `start`, `end` | İki tarih arasındaki satırları tutar, iki uç da dahil. Yıllık veride bir yıl (`2015` ya da `"2015"`); aylık veride ayrıca bir ay (`"2024-07"`) ya da bir tarih (`df["date"].max()`, `datetime.date.today()`). | `start=2015, end=2024` |
| `province` | İl düzeyi olan veri setlerinde. Verilmezse Türkiye gelir; `"all"` bütün illeri verir; il adı, plaka kodu ya da bir liste bazılarını seçer. Türkçe karakter ve büyük-küçük harf fark etmez. | `province="all"`, `province=["Adana", 34]` |
| `save` | Tabloyu ayrıca bir dosyaya yazar; uzantı türü belirler: `.csv`, `.xlsx`, `.dta` (Stata), `.sav` (SPSS), `.parquet`. Tablo yine döndürülür. | `save="veri.xlsx"` |
| `csv_format` | `.csv` için: `"excel"` (varsayılan; `;` ayraç ve virgüllü ondalık, Türkçe Excel'de doğru açılır) ya da `"international"` (`,` ayraç ve noktalı ondalık). | `csv_format="international"` |
| `refresh` | Önbellekteki kopya yerine yeniden indirir. | `refresh=True` |

Argümanlar indirme başlamadan kontrol edilir: yanlış yazılmış bir il, yıllık veride bir ay ya da `.xlsx` için eksik bir ek paket hemen hata verir. Bazı veri setlerinin kendi filtreleri de vardır; isimlerde `sex=`, göçte `origin=`/`destination=` gibi. Bunlar aşağıda her konunun altında anlatılır.

## Konulara göre veri setleri

Her konu, veri setlerini döndürdükleri sütunlarla birlikte listeler. Her tablo `year` ile başlar; il düzeyi olan tablolarda ayrıca `level` (`"country"` ya da `"province"`), `province_code` (plaka kodu) ve `province` vardır. Sayılar tam sayı, oranlar ondalıklıdır; TÜİK'in yayımladığı gibidir (hiç yuvarlanmaz).

### Nüfus

![Türkiye nüfus piramidi, son yıl ve 2007](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/population_pyramid.png)

```python
tuik.get("population", province="all", start=2020)
```

| Kimlik | Ne verir | Kırılım sütunları | Yıllar |
|---|---|---|---|
| `population` | `total`, `male`, `female` | — | 1927 – 2025, iller de |
| `population_by_age` | beşli yaş grubuna göre `total`, `male`, `female` | `age_group` (`"0-4"` … `"85+"`), `age_min` | 1935 – 2025, yalnızca Türkiye |
| `population_indicators` | `growth_rate`, `density`, `median_age`, `median_age_male`, `median_age_female` | — | 1935 – 2025, iller de (bazı sütunlar daha geç başlar) |
| `age_dependency` | geniş yaş gruplarına göre sayılar (`age_0_14`, `age_15_64`, `age_65_plus`, cinsiyete göre de), payları ve toplam, çocuk ve yaşlı bağımlılık oranları | — | 1935 – 2025, iller de |
| `marital_status` | `count` | `status` (`total`, `never_married`, `married`, `divorced`, `widowed`, `unknown`), `sex` (`total`, `male`, `female`) | 1935 – 2025, iller 2008'den |
| `foreign_population` | `total`, `male`, `female` (Türkiye'de yaşayan yabancı uyruklular) | — | 2008 – 2025, iller de |
| `citizenship` | `total` | `country_code`, `country` (uyruk) | 2012 – 2025, iller de |
| `place_of_birth` | `total`, `male`, `female` | `birth_province_code`, `birth_place` (bir il, `"Yurt dışı"` ya da `"Bilinmeyen"`) | 2014 – 2025, iller de |
| `foreign_born_population` | `total`, `male`, `female` | `country_of_birth` | 2014 – 2025, yalnızca Türkiye |

Kırılım sütunu olan tablolar uzundur: her kategori için bir satır, TÜİK yayımlıyorsa bir de `total` satırı. pandas ile süzün, örneğin `df[df["sex"] == "female"]`.

### Hanehalkı

```python
tuik.get("households", province="all", start=2024)
```

| Kimlik | Ne verir | Kırılım sütunları | Yıllar |
|---|---|---|---|
| `households` | `households`, `mean_household_size` ve tipine göre hane sayısı: `one_person`, `single_nuclear_family`, `nuclear_family_plus_others`, `multi_person_no_nuclear` | — | 2008 – 2025, iller de (`households` 2012'den, tipler 2014'ten) |
| `household_size` | 1, 2, … 9 ve 10+ kişilik hane sayısı: `size_1` … `size_9`, `size_10_plus` | — | 2012 – 2025, iller de |

### Doğum, ölüm, evlenme, boşanma

![Türkiye'de yıllara göre doğum ve ölüm sayıları](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/births_deaths.png)

```python
tuik.get("deaths", province=["Ankara", "İzmir"], start=2023)
```

| Kimlik | Ne verir | Yıllar |
|---|---|---|
| `births` | `births`, `crude_birth_rate` (binde), `total_fertility_rate` (kadın başına çocuk) | 2009 – 2025, iller de |
| `deaths` | `deaths`, `crude_death_rate`, `infant_deaths`, `infant_mortality_rate`, `under5_deaths`, `under5_mortality_rate` (oranlar binde) | 2009 – 2025, iller de |
| `marriages` | `marriages`, `crude_marriage_rate`, `mean_age_first_marriage_male`, `mean_age_first_marriage_female` | 2010 – 2025, iller de |
| `divorces` | `divorces`, `crude_divorce_rate` | 2001 – 2025, iller de |

Bu dördünde kırılım sütunu yoktur: her yıl ve yer için bir satır. Grafikler `examples/population_pyramid.py` ve `examples/births_deaths.py` ile çizilir.

### Göç

![Net göç veren ilk 10 il](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration.png)

```python
tuik.get("migration", origin="Adana", start=2024)
```

| Kimlik | Ne verir | Kırılım sütunları | Yıllar |
|---|---|---|---|
| `migration` | iki il arasında göç edenler: `migrants` | `origin_code`, `origin`, `destination_code`, `destination` | 2008 – 2025 |
| `migration_summary` | `inflow`, `outflow`, `net`, `net_migration_rate` (binde) | — | 2008 – 2025, iller de |
| `migration_reasons` | `count` | `direction` (`in`, `out`), `reason` | 2018 – 2025, iller de |
| `migration_reasons_by_education` | `count` | `education`, `reason` | 2018 – 2024, yalnızca Türkiye |
| `migration_reasons_by_age` | `total`, `male`, `female` | `age_group`, `reason` | 2018 – 2024, yalnızca Türkiye |
| `international_migration` | `inflow`, `outflow`, ikisi de cinsiyete göre | — | 2016 – 2024, iller de |
| `international_migration_by_country` | `total`, `male`, `female` | `direction` (`in`, `out`), `citizenship` | 2016 – 2024, yalnızca Türkiye |

- `migration` filtreleri: `origin=` ve `destination=` (il adı, plaka kodu ya da liste). Tek bir `year=` ile `format="matrix"`, 81 × 81 bir çıkış-varış tablosu verir.
- `reason` değerleri: `total`, `job_transfer`, `new_job`, `education`, `family`, `better_housing`, `family_dependent`, `return`, `health_care`, `home_purchase`, `retirement`, `other`, `unknown`.
- `migration_summary`'de Türkiye satırında `inflow = outflow` ve `net = 0` olur: Türkiye içinde bir ilden ayrılan herkes başka bir ile varır.

### İsimler

```python
tuik.get("baby_names", sex="female", start=2024)
```

| Kimlik | Ne verir | Kırılım sütunları | Yıllar |
|---|---|---|---|
| `baby_names` | yeni doğanlara en çok verilen isimler: `rank`, `name`, `count` | `sex` | 2018 – 2025, iller de |
| `common_names` | bütün nüfusta en yaygın isimler: `rank`, `name`, `count` | `sex` | 2018 – 2025, iller de |
| `common_surnames` | en yaygın soyadları: `rank`, `surname`, `count` | — | 2018 – 2025, iller de |

- `sex=`: `"male"` ya da `"female"` (`"erkek"` ve `"kadın"` da olur); verilmezse ikisi de gelir.
- TÜİK her yer, yıl ve cinsiyet için yalnızca ilk 30 sırayı yayımlar. Sayısı eşit isimler aynı sırayı paylaşır; bu yüzden bir grupta 30'dan birkaç fazla ya da eksik satır olabilir.
- `name_upper` / `surname_upper`, TÜİK'in büyük harfli yazımıdır; başka kaynaklarla birleştirmede işe yarar.
- İlk çağrı her yıl ve cinsiyet için ayrı bir tablo indirir (aralarında yaklaşık bir saniye); sonraki çağrılar önbellekten okur.

### Fiyatlar ve işgücü

Bu ikisi ücretsiz bir TÜİK API anahtarı ister; bkz. [API anahtarı](#api-anahtarı).

```python
tuik.get("inflation", start="2025-01")
```

| Kimlik | Ne verir | Yıllar |
|---|---|---|
| `inflation` | aylık `date`, `cpi` (tüketici fiyat endeksi, 2025=100), `monthly_change`, `ytd_change`, `annual_change`, `annual_avg_change` (yüzde, yayımlandığı gibi) | 2005-01'den bugüne, yalnızca Türkiye |
| `unemployment` | aylık `date`, `unemployment_rate`, `employment_rate`, `participation_rate` (yüzde, 15+ yaş), hepsinin mevsimsellikten arındırılmışı da (`_sa`), ve `labour_force`, `employed`, `unemployed` (bin kişi) | 2005-01'den bugüne, yalnızca Türkiye |

- İkisinde de `date` sütunu var; tek bir `merge(on="date")` ile birleşirler.
- TÜİK, TÜFE'yi Ocak 2026'da 2025=100 tabanına taşıdı; önceki aylar TÜİK'in zincirlenmiş geriye dönük serisidir. Hanehalkı İşgücü Araştırması'nın yöntemi 2021'de değişti; 2021 öncesiyle karşılaştırırken dikkatli olun. İki not da `df.attrs["notes"]` içindedir.

### Eğitim ve konut

```python
tuik.get("education", province="all", start=2024)
```

| Kimlik | Ne verir | Kırılım sütunları | Yıllar |
|---|---|---|---|
| `education` | `total`, `male`, `female` ve her cinsiyetin kendi toplamı içindeki payı (`male_pct`, `female_pct`), 6 ve üstü yaş | `education` (`total`, `illiterate`, `literate_no_school`, `primary_school`, `primary_education`, `lower_secondary`, `upper_secondary`, `higher_education`, `masters_or_higher`, `unknown`) | 2008 – 2025, iller de |
| `dwellings` | mülkiyet durumuna (`tenure_owner`, `tenure_tenant`, …), oda sayısına, ısınma türüne ve yakıta göre hane sayıları; `mean_rooms`, `rooms_per_person` | — | 2021 sayımı, iller de |
| `dwelling_facilities` | olanağı konutun `inside` (içinde), `outside` (dışında) olan ya da hiç olmayan (`none`) haneler ve `total` | `facility` (`piped_water`, `toilet`, `bathroom`) | 2021 sayımı, iller de |
| `buildings` | binanın yapım yılına (`built_1980_or_earlier`, …) ve kat sayısına (`floors_1` … `floors_6_or_more`) göre hane sayıları, `mean_floors` | — | 2021 sayımı, iller de |

### Haritalar ve iller

```python
tuik.province_shapes().merge(tuik.get("migration_summary", province="all", start=2025))
```

| Kimlik | Ne verir |
|---|---|
| `provinces` | 81 il: `code` (plaka kodu), `name`, `name_upper` (TÜİK yazımı), `nuts1`, `nuts2`, `nuts3` |
| `province_shapes` | il sınırları, geopandas `GeoDataFrame` olarak: `province_code`, `province`, `nuts1`–`nuts3`, `geometry` (WGS 84). `pip install "tuik[geo]"` gerekir. |

- `province_shapes()`, il düzeyindeki her tabloyla aynı `province_code` ve `province` sütunlarını taşır; harita tek bir `merge` uzaklıktadır. Ardından `.plot("net_migration_rate")` haritayı çizer (sayfanın başındaki harita: [`examples/net_migration_map.py`](https://github.com/ardaggec17-byte/tuik/blob/main/examples/net_migration_map.py)). `.explore()` notebook'ta etkileşimli harita verir (`pip install folium mapclassify` gerekir).
- Sınır dosyası ilk kullanımda TÜİK'in coğrafi portalından (cip.tuik.gov.tr) indirilir ve önbelleğe alınır; pakete gömülü değildir. Yalnızca bugünkü 81 ilin sınırları vardır.
- İl argümanları her yerde yaygın kısa ve eski adları da tanır: Afyon, Antep, Urfa, Maraş, K.Maraş, İçel ve Elaziz.

## SDMX tabloları

Yukarıdaki veri setlerinin ötesinde `tuik`, TÜİK'in SDMX servisindeki yaklaşık 600 tablonun hepsine ulaşır (fiyatlar, işgücü, ulusal hesaplar, sanayi, dış ticaret, tarım, trafik, çevre ve daha fazlası). Kimlikleri `DF_` ile başlar; `search()` bunları katalog veri setlerinden sonra listeler ve ücretsiz bir [API anahtarı](#api-anahtarı) gerekir.

```python
tuik.search("trafik kaza")  # DF_TRAFIK_KAZA_HAFTANIN_GUNLERI_OLU_YARALI_V1 gibi kimlikler
df = tuik.get("DF_TRAFIK_KAZA_HAFTANIN_GUNLERI_OLU_YARALI_V1", start=2025)
```

| period | kaza_olum_durum | gun | trafik_kaza_gosterge | is_total | value |
|---|---|---|---|---|---|
| 2025 | Kaza Yerinde | Pazartesi | Ölü Sayısı | False | 360 |
| 2025 | Kaza Yerinde | Salı | Ölü Sayısı | False | 319 |
| … | | | | | |
| 2025 | Kaza Yerinde | Toplam | Ölü Sayısı | True | 2541 |

- Gözlem başına bir satır: `period` (TÜİK'in yayımladığı gibi: `2025`, `2025-03`, `2025-Q1`), `date` (dönemin ilk günü), sonra her kırılım için bir etiket ve bir `_code` sütunu, `is_total`, `value` ve `status`.
- Sütun adları TÜİK'in Türkçe kavram adlarından gelir (`gun`, `cinsiyet`); etiketler yayımlandığı gibi Türkçe kalır (`lang="en"` ile İngilizce, aşağıda).
- `is_total`, tablodaki başka satırların toplamı olan satırda `True` olur ("Toplam" kategorisi, alt grupları da bulunan bir yaş grubu gibi üst kodlar ya da bölgelerinin yanında Türkiye). `df[~df["is_total"]]` yalnızca en ayrıntılı satırları bırakır; hiçbir şey iki kez sayılmaz.
- Bütün tabloda tek değeri olan kırılımlar sütun olmaz; `df.attrs["constant"]` içindedir.
- Her tablo indirilirken kontrol edilir: TÜİK'in kendi rakamlarında bir toplam parçalarının toplamından farklıysa `TuikDataWarning` bunu söyler (endeks ve oran tabloları kontrol edilmez).
- `start`, `end`, `save` ve `refresh` her veri setindeki gibi çalışır (`"2024-Q2"` değil, `start="2024-04"`). Tablo 7 gün önbellekte tutulur.
- Pakette ya da bir sunucuda hiçbir veri tutulmaz: her tablo sizin anahtarınızla TÜİK'ten indirilir. Birkaç tablo 100 MB'ı aşar ve birkaç dakika sürer; önce bir uyarı bunu söyler, uzun indirmelerde bir ilerleme satırı görünür (`progress=False` gizler). TÜİK'in listelediği birkaç tabloda henüz veri yok; `search()` bunları işaretler, `get()` indirmeden bunu söyler.

### Tabloda ne var, ve yalnızca bir kısmını indirmek

```python
info = tuik.sdmx_info("DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1")  # veri indirilmez
deniz = tuik.get(
    "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1",
    filters={"alici_ortam": "Deniz", "olcu_birimi": "Yüzde"},
)
en = tuik.get("DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1", lang="en")
```

- `sdmx_info()` her kırılımı, tablonun gerçekten kullandığı kodlarla (TÜİK'in kod listelerinde çok daha fazlası var), etiketleriyle ve `get()`'in onları toplam sayıp saymadığıyla listeler; örnek bir filtreyle kısa bir özet yazdırır. `info.attrs` başlıkları, sürümleri ve verinin olduğu yılları tutar.
- `filters=` TÜİK'ten yalnızca istediğiniz satırları ister. Anahtarlar sütun adları (Türkçe ya da İngilizce) ya da SDMX kimlikleridir (`"ALICI_ORTAM"`); değerler kod ya da etikettir, tek başına ya da liste olarak. Büyük/küçük harf ve Türkçe harfler fark etmez. Yanlış yazılmış bir sütun ya da değer, hiçbir şey indirilmeden önerilerle birlikte `ValueError` verir.
- `start`/`end` da TÜİK'e gönderilir; yalnızca o yıllar indirilir.
- `lang="en"` TÜİK'in İngilizce etiketlerini ve İngilizce sütun adlarını verir (`receiving_bodies`, `treatment_status`); kodlar, değerler ve `is_total` iki dilde de aynıdır.

### Tabloyu kontrol etmek, revizyonlarını izlemek, çok sayıda tablo indirmek

```python
rapor = tuik.quality("DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1")  # eksik ya da tutarsız ne var
degisen = tuik.revisions(
    "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"
)  # TÜİK sizdeki kopyadan beri neyi değiştirdi
tuik.download(["DF_TARMSAL_ALET", "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1", "births"], "veri")
tuik.update_catalog()  # bu tuik sürümünden sonra TÜİK'in eklediği tablolar
```

- `quality()` her bulgu için bir satır döndürür: parçalarının toplamından farklı toplamlar (parçaların toplamı `expected` sütununda), boş yayımlanan değerler (TÜİK'in verdiği nedenle), bir serinin atladığı dönemler ve erken biten seriler. Sayılar `rapor.attrs["summary"]` içindedir. Bulgu her zaman hata demek değildir, bakılması gereken yerdir: TÜİK gizli değerleri saklar, eski serileri bilerek bitirir.
- `revisions()` tabloyu önbelleğinizdeki kopyayla karşılaştırır; TÜİK'in değiştirdiği, kaldırdığı ya da sonradan doldurduğu her değeri eski ve yeni sayısıyla döndürür. İlk çağrı yalnızca bir kopya saklar; izlemek istediğiniz tablolar için bir kez çağırın. Yeni bir indirme eski değerleri değiştirirse `get()` de uyarır. `clear_cache()` bu kayıtları siler.
- `download()` her tabloyu kendi dosyasına kaydeder (`<id>.csv` ya da `format="xlsx"`, `"dta"`, `"sav"`, `"parquet"`), sırayla birer birer. Var olan dosyalar atlanır; yarıda kalırsa aynı çağrıyı yeniden çalıştırmak kaldığı yerden sürdürür. Her tablonun durumunu döndürür.
- `update_catalog()` TÜİK'in güncel tablo listesini indirir (iki küçük istek); yeni, kaldırılan ve güncellenen tabloları döndürür. `search()` ve `get()` bundan sonra yeni listeyi kullanır.

## API anahtarı

`inflation`, `unemployment` ve `DF_` tabloları TÜİK'in resmî SDMX web servisinden gelir; bu servis ücretsiz, kişisel bir API anahtarı ister. Diğer bütün veri setleri anahtarsız çalışır.

1. [veriportali.tuik.gov.tr](https://veriportali.tuik.gov.tr) adresinde hesap açın ve giriş yapın.
2. "Kullanıcı Bilgileri" sayfasında telefonunuzu SMS ile doğrulayın ve API anahtarı üretin. Türk telefon numaranız yoksa erişim için info@tuik.gov.tr adresine yazın.
3. Anahtarı `TUIK_API_KEY` ortam değişkenine koyun ve Python'u yeniden başlatın:

```powershell
# Windows (PowerShell)
[Environment]::SetEnvironmentVariable("TUIK_API_KEY", "<anahtarınız>", "User")
```

```bash
# macOS / Linux (satırı ~/.bashrc ya da ~/.zshrc dosyasına ekleyin)
export TUIK_API_KEY="<anahtarınız>"
```

```python
# Colab / Jupyter, yalnızca bu oturum için
import os

os.environ["TUIK_API_KEY"] = "<anahtarınız>"
```

Anahtarınızı paylaştığınız kodlara ya da notebook'lara asla yapıştırmayın. Anahtar yoksa fonksiyonlar bu adımları anlatan bir `tuik.TuikAuthError` verir. Anahtar yalnızca veri indirmek gerektiğinde okunur: son 7 günde indirilen tablo önbellekten gelir. Anahtar çalışmayı bırakırsa önbellekteki eski kopya bir uyarıyla döndürülür. Servis yavaştır ve istekler arasında beklenmesini ister; bu yüzden ilk indirme bir dakikayı bulabilir.

## Kullanım notları

**Spyder ve Jupyter**

- Spyder'da bir dosyayı çalıştırmak (F5) yalnızca ekrana yazdırılanı gösterir: `print(df)` kullanın ya da tabloyu Variable Explorer'da açın.
- `%pip install` Spyder konsolunda çalışmaz. Spyder'ın kullandığı Python ile bir terminalden kurun: `python -m pip install -U tuik`.
- `AttributeError: module 'tuik' has no attribute ...` hatası eski bir sürüm kurulu demektir: `pip install -U tuik` çalıştırıp çekirdeği yeniden başlatın.

**Önbellek**

- İndirilenler bilgisayarınızda 7 gün saklanır (Windows'ta `%LOCALAPPDATA%\tuik\Cache` altında). İkinci çağrı anında gelir ve internetsiz çalışır.
- `refresh=True` yeniden indirir; `tuik.clear_cache()` önbelleği siler; `TUIK_CACHE_DIR` yerini değiştirir.
- TÜİK'e ulaşılamazsa ve eski bir kopya varsa, o kopya bir uyarıyla döndürülür.
- Büyük indirmeler (`migration` gibi) ilerleme çubuğu gösterir; `TUIK_PROGRESS=0` kapatır.

**Bir sayının kaynağı**

Her tablo kaynağını `df.attrs` içinde taşır (`source`, `source_url`, `retrieved_at`, `tuik_version`). pandas `merge` ve `concat` bunları düşürür; bu yüzden `tuik.cite(df)`'i birleştirilmiş tabloya değil, `tuik`'in döndürdüğü tabloya uygulayın.

## Veri notları

- 2007'den önce yalnızca sayım yılları vardır (1927, 1935, 1940, …, 1990, 2000); 2007'den itibaren veri yıllıktır. Eksik yıllar doldurulmaz.
- İller tarihseldir: 1927'de 62, 1990'da 73, 2000'den itibaren 81. Eski adlar bugünkü illere eşlenir (İçel → Mersin); kaldırılmış birimler TÜİK'teki adıyla, boş `province_code` ile kalır.
- TÜİK'in kendi rakamları birkaç yerde tutarsızdır (örneğin 1960 Amasya). `tuik` bunları düzeltmez ya da gizlemez; bir kontrol tutmazsa `TuikDataWarning` ile uyarır. TÜİK servisindeki bir değişiklik `TuikResponseError` verir.
- Hata ve uyarı türleri `tuik`'ten içe aktarılabilir: `TuikError` (temel), `TuikConnectionError`, `TuikResponseError`, `TuikAuthError`, `ProvinceNotFoundError`, `TuikDataWarning`.

## Atıf

**Verinin kaynağı olarak TÜİK'i mutlaka belirtin.** TÜİK'in [yasal uyarısı](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari), kaynak gösterilmek şartıyla yayımlanan verilerin izin almadan kullanılmasına olanak tanır. Bu pakete de atıf yapmanız memnuniyetle karşılanır.

```python
tuik.cite(df)  # bir sonucun TÜİK kaynağı ve indirme tarihi, ayrıca paket
```

Ayrıca bkz. [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## Eski fonksiyonlar

`tuik.datasets()` ve `tuik.dataset()` 0.6.0'dan beri kullanımdan kalkıyor: `FutureWarning` verirler ve ileriki bir sürümde kaldırılacaklar. Veri setlerini listelemek için `tuik.search()`, indirmek için `tuik.get(id)` kullanın. O zamana kadar `dataset(ad)`, portal tablolarını TÜİK'in özgün Türkçe sütun başlıklarıyla döndürmeye devam eder.

## Ayrıca bakınız

TÜİK'in genel kataloğu için [pytuik](https://pypi.org/project/pytuik/).

## Lisans

MIT, bkz. [LICENSE](https://github.com/ardaggec17-byte/tuik/blob/main/LICENSE).
