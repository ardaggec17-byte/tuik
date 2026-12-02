# tuik

Türkçe | [English](https://github.com/ardaggec17-byte/tuik/blob/main/README.md)

TÜİK (Türkiye İstatistik Kurumu) nüfus ve göç verileri için resmi olmayan Python istemcisi.

> Bu proje resmî değildir. TÜİK (Türkiye İstatistik Kurumu) ile ilgisi veya bağlantısı yoktur; TÜİK tarafından desteklenmemekte ya da onaylanmamaktadır.

[![PyPI](https://img.shields.io/pypi/v/tuik)](https://pypi.org/project/tuik/)
[![Python versions](https://img.shields.io/pypi/pyversions/tuik)](https://pypi.org/project/tuik/)
[![CI](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/ci.yml)
[![Live service check](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml/badge.svg)](https://github.com/ardaggec17-byte/tuik/actions/workflows/live.yml)

![Net göç veren ilk 10 il, 2008-2025](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration.png)

## Kurulum

```bash
pip install tuik
```

Python 3.10 veya üstü gerekir. Veri ilk kullanımda TÜİK'ten indirilir; pakete hiçbir TÜİK istatistiği gömülü değildir.

## Kullanım

### `tuik.migration()`

İller arası göç: her yıl için her çıkış/varış il çifti başına bir satır (2008'den itibaren).

```python
import tuik

tuik.migration(year=2024, origin="Adana").head()
```

```
   year  origin_code origin  destination_code     destination  migrants
0  2024            1  Adana                 2        Adıyaman       755
1  2024            1  Adana                 3  Afyonkarahisar       252
2  2024            1  Adana                 4            Ağrı       137
3  2024            1  Adana                 5          Amasya       122
4  2024            1  Adana                 6          Ankara      3684
```

Tek bir `year` ile birlikte `format="matrix"` kullanırsanız 81 x 81 çıkış-varış matrisi elde edersiniz.

### `tuik.population()`

Toplam, erkek ve kadın nüfus. Varsayılan olarak yalnızca Türkiye toplamı gelir; `province="all"` tüm illeri getirir, ayrıca il adı veya plaka kodu verebilirsiniz.

```python
tuik.population().head()
```

```
   year    level  province_code province     total      male    female
0  1927  country           <NA>  Türkiye  13648270   6563879   7084391
1  1935  country           <NA>  Türkiye  16158018   7936770   8221248
2  1940  country           <NA>  Türkiye  17820950   8898912   8922038
3  1945  country           <NA>  Türkiye  18790174   9446580   9343594
4  1950  country           <NA>  Türkiye  20947188  10527085  10420103
```

```python
tuik.population(province="all", year=2024).head()
```

```
   year     level  province_code        province    total     male   female
0  2024  province              1           Adana  2280484  1140836  1139648
1  2024  province              2        Adıyaman   611037   309540   301497
2  2024  province              3  Afyonkarahisar   750193   375263   374930
3  2024  province              4            Ağrı   499801   258828   240973
4  2024  province              5          Amasya   342378   171766   170612
```

### `tuik.population_by_age()`

Türkiye nüfusu, beşer yıllık yaş gruplarına göre.

```python
tuik.population_by_age(year=2024).head()
```

```
   year age_group  age_min    total     male   female
0  2024       0-4        0  5082386  2606763  2475623
1  2024       5-9        5  6385085  3274360  3110725
2  2024     10-14       10  6459094  3314979  3144115
3  2024     15-19       15  6428530  3298654  3129876
4  2024     20-24       20  6334629  3235130  3099499
```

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
