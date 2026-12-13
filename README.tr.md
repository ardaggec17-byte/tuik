# tuik

Türkçe | [English](https://github.com/ardaggec17-byte/tuik/blob/main/README.md)

Türkiye'nin resmî istatistikleri, tek satır Python ile düzenli pandas tabloları olarak. `tuik`; nüfus, göç, doğum, ölüm, evlenme, isim, eğitim, konut, enflasyon ve işsizlik verilerini TÜİK'ten (Türkiye İstatistik Kurumu) indirir, kontrol eder ve İngilizce sütun adlarıyla temiz bir `DataFrame` döndürür; analize ya da Excel, Stata, SPSS'e kaydetmeye hazır.

```python
import tuik

tuik.search("nüfus")  # veri setini bul
df = tuik.get("population", province="all", start=2020)  # indir
```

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

## Kullanım

### `tuik.provinces()`

81 ilin statik referans listesi (plaka kodu, ad, TÜİK'in büyük harfli yazımı, İBBS kodları). Diğer fonksiyonlarda il argümanı olarak ad (büyük/küçük harf ve Türkçe karakter duyarsız) veya plaka kodu verilebilir.

```python
tuik.provinces().head()
```

```
   code            name      name_upper nuts1 nuts2  nuts3
0     1           Adana           ADANA   TR6  TR62  TR621
1     2        Adıyaman        ADIYAMAN   TRC  TRC1  TRC12
2     3  Afyonkarahisar  AFYONKARAHİSAR   TR3  TR33  TR332
3     4            Ağrı            AĞRI   TRA  TRA2  TRA21
4     5          Amasya          AMASYA   TR8  TR83  TR834
```

Yukarıdaki grafiği de içeren tam örnek [`examples/internal_migration.ipynb`](https://github.com/ardaggec17-byte/tuik/blob/main/examples/internal_migration.ipynb) dosyasındadır (matplotlib için `pip install "tuik[examples]"`).

## Diğer veri setleri (v0.2)

On iki fonksiyon daha, TÜİK Nüfus İstatistikleri Portalı'ndan temiz DataFrame'ler döndürür. Hepsinin imzası `tuik.<fonksiyon>(province=None, year=None, refresh=False)` biçimindedir, `province` ve `year` için `population()` gibi davranır ve `year, level, province_code, province` sütunlarıyla başlar. Sayımlar nullable `Int64`; oranlar, yaşlar ve ortalamalar `Float64` olur. Değerler TÜİK'in yayımladığı gibidir (yuvarlanmaz). Aşağıdaki yıl aralıkları, aksi belirtilmedikçe hem Türkiye hem iller için geçerlidir; yeni yıllar TÜİK yayımladıkça gelir.

| Fonksiyon | Ana sütunlar | Yıllar |
|---|---|---|
| `births()` | `births`, `crude_birth_rate`, `total_fertility_rate` | 2009-2025 |
| `deaths()` | `deaths`, `crude_death_rate`, `infant_deaths`, `infant_mortality_rate`, `under5_deaths`, `under5_mortality_rate` | 2009-2025 |
| `marriages()` | `marriages`, `crude_marriage_rate`, `mean_age_first_marriage_male`, `mean_age_first_marriage_female` | 2010-2025 |
| `divorces()` | `divorces`, `crude_divorce_rate` | 2001-2025 |
| `migration_summary()` | `inflow`, `outflow`, `net`, `net_migration_rate` | 2008-2025 |
| `international_migration()` | `inflow`, `inflow_male`, `inflow_female`, `outflow`, `outflow_male`, `outflow_female` | 2016-2024 |
| `migration_reasons()` | uzun: `direction` (`in`/`out`), `reason`, `count` | 2018-2025 |
| `population_indicators()` | `growth_rate`, `density`, `median_age`, `median_age_male`, `median_age_female` | Türkiye 1935-2025; iller: `density` 1935-, `median_age*` 1985-, `growth_rate` 2008- |
| `age_dependency()` | `total`, `age_0_14`, `age_15_64`, `age_65_plus` (ve `male_*`/`female_*`), `share_*`, bağımlılık oranları | 1935-2025 (illerde 1940 yok) |
| `households()` | `households`, `mean_household_size`, `one_person`, `nuclear_family_plus_others`, `single_nuclear_family`, `multi_person_no_nuclear` | 2008-2025 (`households` 2012-, hanehalkı tipleri 2014-, `mean_household_size` 2008-) |
| `marital_status()` | uzun: `status`, `sex`, `count` | Türkiye 1935-2025; iller 2008-2025 |
| `foreign_population()` | `total`, `male`, `female` | 2008-2025 |

```python
tuik.deaths(province=["Ankara", "İzmir"], year=2023)
```

```
   year     level  province_code province  deaths  crude_death_rate  infant_deaths  infant_mortality_rate  under5_deaths  under5_mortality_rate
0  2023  province              6   Ankara   29856               5.1            463                    8.5            566                   10.3
1  2023  province             35    İzmir   30842               6.9            317                    8.1            384                    9.8
```

```python
tuik.births(year=2023)  # Türkiye
tuik.marriages(year=2023)
tuik.divorces(year=2023)
tuik.international_migration(province="İstanbul", year=2024)
tuik.population_indicators(year=2024)
tuik.age_dependency(year=2024)
tuik.households(year=2024)
tuik.foreign_population(year=2024)
```

`migration_reasons()` ve `marital_status()` uzun tablolardır:

```python
tuik.migration_reasons(province="Ankara", year=2024).head()
```

```
   year     level  province_code province direction        reason   count
0  2024  province              6   Ankara        in         total  202402
1  2024  province              6   Ankara        in  job_transfer   24074
2  2024  province              6   Ankara        in       new_job   19217
3  2024  province              6   Ankara        in     education   32839
4  2024  province              6   Ankara        in        family   11609
```

**`migration_summary()` ve Türkiye satırı.** İller için `inflow` (gelen), `outflow` (giden) ve `net` verir. TÜİK, Türkiye için yalnızca tek bir "toplam iç göç" değeri yayımlar; ülke içi göçte gidenler ile gelenler aynı kişiler olduğundan Türkiye satırlarında `inflow = outflow = toplam`, `net = 0` ve `net_migration_rate = 0.0` olur.

```python
tuik.migration_summary(province=["Ankara", "İstanbul"], year=2024)
```

```
   year     level  province_code  province  inflow  outflow    net  net_migration_rate
0  2024  province              6    Ankara  202402   150373  52029                 8.9
1  2024  province             34  İstanbul  395485   369453  26032                 1.6
```

**İl takma adları.** Yaygın kısa ve eski adlar tanınır: Afyon, Antep, Urfa, Maraş, K.Maraş, İçel ve Elaziz (resmî adlara ve plaka kodlarına ek olarak).

### `tuik.datasets()` ve `tuik.dataset()` (kullanımdan kalkıyor)

> 0.6.0'dan itibaren `FutureWarning` verir ve ileriki bir sürümde kaldırılacak. Veri setlerini listelemek için `tuik.search()`, indirmek için `tuik.get(id)` kullanın.

`datasets()` portalın 50 veri setlik kataloğunu listeler (`name`, `title_tr`, `topic`, `function`, `supported`, `page`). `dataset()` desteklenen 27 veri setinden istediğinizi TÜİK'in özgün Türkçe sütun başlıklarıyla döndürür.

```python
tuik.datasets().head(3)
```

```
            name                 title_tr   topic function  supported   page
0     CanliDogum       Canlı Doğum Sayısı  births   births       True  Dogum
1  KabaDogumHizi          Kaba Doğum Hızı  births   births       True  Dogum
2   ToplamDoHizi  Toplam Doğurganlık Hızı  births   births       True  Dogum
```

```python
tuik.dataset("CanliDogum", year=2023)
```

```
   year    level  province_code province  Canlı Dogum Sayısı
0  2023  country           <NA>  Türkiye              963075
```

Desteklenmeyen veri setleri (ek filtre gerektirenler) `ValueError` fırlatır; bilinmeyen adlarda yakın bir öneri sunulur. `dataset()` için bir veri setinin Türkiye ve il tabloları farklı sütunlara sahip olabilir (örneğin `UlkeIciGoc`).

## İsimler (v0.3)

Üç fonksiyon, TÜİK'in isim istatistiklerini Türkiye ve iller için 2018'den itibaren döndürür:

| Fonksiyon | Ne döndürür |
|---|---|
| `baby_names(sex=None, province=None, year=None, refresh=False)` | Yeni doğan bebeklere en çok verilen isimler |
| `common_names(sex=None, province=None, year=None, refresh=False)` | Tüm nüfusta en çok kullanılan isimler |
| `common_surnames(province=None, year=None, refresh=False)` | En yaygın soyadları |

`province` ve `year`, `population()` ile aynı şekilde çalışır (`year=None` mevcut bütün yılları döndürür). `sex` için `None` (ikisi), `"male"` ya da `"female"` verilir (`"erkek"` ve `"kadın"` da kabul edilir). Sütunlar `year, level, province_code, province, sex, rank, name, count, name_upper` şeklindedir; `common_surnames()` içinde `sex` yoktur, `surname` ve `surname_upper` kullanılır. `year=None` ile her yıl (ve her cinsiyet) için ayrı bir tablo, aralarında yaklaşık 1 sn bırakılarak indirilir; bu yüzden ilk çağrı biraz sürer, sonraki çağrılar önbellekten okunur.

```python
tuik.baby_names(sex="female", year=2024).head(3)
```

```
   year    level  province_code province     sex  rank    name  count name_upper
0  2024  country           <NA>  Türkiye  female     1   Defne   7447      DEFNE
1  2024  country           <NA>  Türkiye  female     2    Asel   7337       ASEL
2  2024  country           <NA>  Türkiye  female     3  Zeynep   6523     ZEYNEP
```

```python
tuik.common_names(sex="male", year=2024).head(3)
```

```
   year    level  province_code province   sex  rank     name    count name_upper
0  2024  country           <NA>  Türkiye  male     1   Mehmet  1285141     MEHMET
1  2024  country           <NA>  Türkiye  male     2  Mustafa  1066554    MUSTAFA
2  2024  country           <NA>  Türkiye  male     3    Ahmet   863817      AHMET
```

```python
tuik.common_surnames(year=2024).head(3)
```

```
   year    level  province_code province  rank surname    count surname_upper
0  2024  country           <NA>  Türkiye     1  Yılmaz  1174516        YILMAZ
1  2024  country           <NA>  Türkiye     2    Kaya   894360          KAYA
2  2024  country           <NA>  Türkiye     3   Demir   871107         DEMİR
```

Türkiye'de 2024'te bebeklere en çok verilen 5 isim:

| Sıra | Erkek | Sayı | Kız | Sayı |
|---|---|---|---|---|
| 1 | Alparslan | 8070 | Defne | 7447 |
| 2 | Göktuğ | 5674 | Asel | 7337 |
| 3 | Yusuf | 4870 | Zeynep | 6523 |
| 4 | Metehan | 4756 | Asya | 5029 |
| 5 | Ömer Asaf | 4237 | Gökçe | 4754 |

Notlar:

- TÜİK her yer, yıl ve cinsiyet için yalnızca ilk 30 sırayı yayımlar.
- Sayısı eşit olan isimler aynı sırayı paylaşır; bu yüzden bir grupta 30'dan fazla satır olabilir (eşitlikten sonra sıra atlandığında daha az da olabilir).
- Veri 2018'den itibaren vardır.
- `name` ve `surname`, TÜİK'in büyük harfli yazımının Türkçe kurallarla başlık düzenine çevrilmiş hâlidir ("İLAYDA", "İlayda" olur); `name_upper` ve `surname_upper` TÜİK'in özgün yazımını korur.

## Haritalar (v0.4)

`tuik.province_shapes()`, 81 ilin sınırlarını geopandas `GeoDataFrame` olarak verir. İçindeki `province_code` ve `province` sütunları diğer bütün il tablolarındakiyle aynıdır, yani harita tek bir `merge` uzaklığındadır. İsteğe bağlı harita eklentisi gerekir:

```bash
pip install "tuik[geo]"
```

```python
import tuik

net = tuik.migration_summary(province="all", year=2025)
m = tuik.province_shapes().merge(net, on=["province_code", "province"])
m.plot("net_migration_rate", cmap="RdBu", legend=True)  # resim (matplotlib)
m.explore("net_migration_rate")  # notebook'ta etkileşimli harita
```

![İllere göre net iç göç hızı, 2025](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

Bu grafiğin tam kodu: [`examples/net_migration_map.py`](examples/net_migration_map.py).

- Sütunlar: `province_code` (Int64), `province`, `nuts1`, `nuts2`, `nuts3`, `geometry`. Her il bir satır, koordinatlar WGS 84 (EPSG:4326).
- Birleştirmeyi `province_code` ve `province` sütunlarının ikisiyle yapın; böylece pandas `province_x` / `province_y` oluşturmaz.
- `.explore()` için ayrıca `pip install folium mapclassify` gerekir.
- Sınır dosyası TÜİK Coğrafi İstatistik Portalı'ndan (cip.tuik.gov.tr) gelir. İlk kullanımda indirilir ve diğer veriler gibi önbelleğe alınır; pakete gömülü değildir. İl adları ve NUTS kodları `tuik.provinces()` tablosundan alınır.
- Yalnızca bugünkü 81 ilin sınırı vardır. Tarihî illerin (örneğin 1927 nüfus tablolarındakiler) `province_code` değeri yoktur, birleştirmede düşerler.
- Diğer bütün tablolarda olduğu gibi harita verisinde de kaynak olarak TÜİK'i gösterin (`tuik.cite(df)`).

## Enflasyon ve işsizlik (v0.5)

`tuik.inflation()` ve `tuik.unemployment()`, Ocak 2005'ten itibaren aylık ulusal serileri verir: her ay bir satır ve bir `date` sütunu. Böylece iki tablo tek bir `merge` ile birleşir:

```python
import tuik

df = tuik.inflation().merge(tuik.unemployment(), on="date")
df[["date", "annual_change", "unemployment_rate_sa"]].tail()
```

4 Aralık 2026 tarihli çıktı (birleştirme iki tabloda da bulunan ayları tutar):

```
          date  annual_change  unemployment_rate_sa
257 2026-06-01          32.11                   7.7
258 2026-07-01          31.75                   8.2
259 2026-08-01          31.51                   7.8
260 2026-09-01          29.73                   8.4
261 2026-10-01          29.77                   8.3
```

- `inflation()` sütunları: `date`, `cpi` (tüketici fiyat endeksi, 2025=100), `monthly_change` (aylık), `ytd_change` (önceki yılın Aralık ayına göre), `annual_change` (yıllık), `annual_avg_change` (on iki aylık ortalamalara göre). Değişimler yüzde cinsinden, yayımlandığı gibidir.
- `unemployment()` sütunları: `date`, `unemployment_rate` (işsizlik oranı), `employment_rate` (istihdam oranı), `participation_rate` (işgücüne katılım oranı). Oranlar yüzde cinsinden, 15 yaş ve üstü, iki cinsiyetin toplamıdır; her birinin mevsimsellikten arındırılmış hâli de vardır (`_sa`). Ayrıca `labour_force` (işgücü), `employed` (istihdam) ve `unemployed` (işsiz) bin kişi cinsinden, mevsimsellikten arındırılmamış olarak gelir.
- TÜİK, Ocak 2026'da TÜFE'nin baz yılını 2025=100 olarak değiştirdi. Önceki aylar TÜİK'in geriye doğru zincirlediği seridir; değişim oranları yayımlandığı gibidir. TÜİK, 2021'de Hanehalkı İşgücü Araştırması'nın yöntemini değiştirdi; 2021 öncesiyle sonrasını karşılaştırmadan önce TÜİK'in metaverisine bakın. İki not da `df.attrs["notes"]` içindedir.

### TÜİK API anahtarınız

Bu iki fonksiyon TÜİK'in resmî SDMX web servisini kullanır ve ücretsiz, kişisel bir API anahtarı gerektirir. Paketin diğer bütün fonksiyonları anahtarsız çalışır.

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

## Sonuçları kaydetme

Her veri fonksiyonuna ya da `tuik.get()`'e `save=` verin (bkz. [Hızlı başlangıç](#hızlı-başlangıç)):

```python
df = tuik.population(province="all", start=2020, end=2024, save="nufus.xlsx")
```

Döndürülen tabloyu pandas ile de kaydedebilirsiniz, örneğin `df.to_csv("nufus.csv", index=False, encoding="utf-8-sig")`.

Diskteki önbellek (aşağıya bakın) paketin kendi indirme önbelleğidir, sizin veriniz değildir; ona güvenmeyin ve düzenlemeyin.

## Spyder ve Jupyter

- Spyder'da dosyayı çalıştırınca (F5) yalnızca `print` edilenler görünür. `print(df)` yazın ya da tabloyu Variable Explorer'da açın.
- `%pip install` Spyder konsolunda çalışmaz. Spyder'ın kullandığı Python ile sistem terminalinden kurun: `python -m pip install -U tuik`.
- `AttributeError: module 'tuik' has no attribute ...` hatası eski bir sürüm kurulu demektir: `pip install -U tuik` çalıştırıp çekirdeği (kernel) yeniden başlatın.

## Önbellek

İndirilen yanıtlar diskte saklanır (`platformdirs` kullanıcı önbellek dizini; Windows'ta örneğin `%LOCALAPPDATA%\tuik\Cache`) ve 7 gün boyunca yeniden kullanılır.

- `refresh=True` önbelleği yok sayar ve yeniden indirir.
- `tuik.clear_cache()` tüm önbellek dosyalarını siler.
- `TUIK_CACHE_DIR` ortam değişkeni önbellek konumunu değiştirir.
- Göç verisinin indirilmesi yaklaşık 1-2 dakika sürer ve ilerleme çubuğu gösterir; kapatmak için `TUIK_PROGRESS=0` kullanın.
- TÜİK'e ulaşılamazsa ve süresi dolmuş bir önbellek varsa, eski veri uyarıyla birlikte döndürülür.

Her sonuç, kaynak bilgisini `df.attrs` içinde taşır (`source`, `source_url`, `retrieved_at`, `tuik_version`).

## Veri notları

- 2007'den önce yalnızca sayım yılları vardır (1927, 1935, 1940, ..., 1990, 2000); 2007'den itibaren veri yıllıktır. Eksik yıllar doldurulmaz.
- İl yapısı tarihîdir: 1927'de 62, 1990'da 73, 2000'den itibaren 81 il. Eski adlar bugünkü illerle eşlenir (örneğin İçel, Mersin olur); kaldırılmış birimler TÜİK'teki adıyla ve boş `province_code` ile tutulur.
- Kaynağın kendisi bazı yerlerde tutarsızdır (örneğin 1960 Amasya rakamları). Paket bu verileri düzeltmez ya da gizlemez; beklenmeyen tutarsızlıklarda `TuikDataWarning` uyarısı verir, bilinen istisnalar kodda listelenir. TÜİK yanıtlarında yapısal bir değişiklik olursa `TuikResponseError` fırlatılır.
- Veri, kullanım anında TÜİK'in nüfus portalından indirilir; pakete TÜİK istatistiği gömülü değildir.
- pandas `merge` ve `concat` işlemleri `df.attrs` bilgisini siler; bu yüzden `tuik.cite(df)` fonksiyonunu birleştirilmiş tabloya değil, `tuik`'in döndürdüğü tabloya uygulayın.
- Hatalar ve uyarılar: `TuikError` (temel sınıf), `TuikConnectionError`, `TuikResponseError`, `ProvinceNotFoundError` ve `TuikDataWarning` doğrudan `tuik` paketinden içe aktarılabilir, örneğin `from tuik import TuikResponseError`.

## Atıf

**Verinin kaynağı olarak her zaman TÜİK'i belirtin.** TÜİK'in [yasal uyarısı](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari), yayımlanan verilerin kaynak gösterilmesi koşuluyla izin gerekmeksizin yeniden kullanılmasına olanak tanır. Sonuçlarınızı yayımlarken TÜİK'i kaynak gösterin (örneğin `tuik.cite(df)` ile). Bu paketi de belirtmeniz memnuniyetle karşılanır.

```python
tuik.cite()  # paket için atıf metni üretir
tuik.cite(df)  # ayrıca bir sonucun TÜİK kaynağını ve erişim tarihini belirtir
```

Ayrıca bkz. [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## Ayrıca bakınız

TÜİK'in genel kataloğuna erişim için [pytuik](https://pypi.org/project/pytuik/) paketine bakın.

## Lisans

MIT, bkz. [LICENSE](https://github.com/ardaggec17-byte/tuik/blob/main/LICENSE).
