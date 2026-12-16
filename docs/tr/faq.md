# Sık sorulanlar

## `module 'tuik' has no attribute ...` hatası alıyorum

Eski bir sürüm kuruludur. `pip install -U tuik` çalıştırın, sonra Python'u (Spyder ya da Jupyter'de çekirdeği) yeniden başlatın.

## `TuikAuthError` ne demek

İstediğiniz veri TÜİK'in API anahtarını istiyor ama anahtar bulunamadı ya da kabul edilmedi. [API anahtarı](api-key.md) sayfasındaki adımları izleyin. Anahtarı yeni tanımladıysanız Python'u, Spyder'ı ya da Jupyter'i tamamen kapatıp açın.

Anahtar yalnızca `inflation`, `unemployment` ve `DF_` tabloları için gerekir.

## İndirme neden uzun sürüyor

TÜİK'in SDMX servisi istekler arasında beklenmezse cevap vermeyi kesebiliyor. Bu yüzden `tuik` bu servise ardışık isteklerde 12,5 saniye bekler. Büyük tablolarda dosyanın kendisi de zaman alır.

- Yalnızca gereken kısmı indirin: `filters=`, `start=` ve `end=`.
- Aynı tabloyu yeniden istediğinizde 7 gün boyunca bilgisayarınızdaki kopya kullanılır ve beklemezsiniz.
- Uzun indirmelerde ilerleme çubuğu görünür. `DF_` tablolarında `progress=False` gizler; `TUIK_PROGRESS=0` ortam değişkeni hepsinde kapatır.

## Sayılar TÜİK'in sitesindekiyle aynı mı

`tuik` değerleri değiştirmez ve yuvarlamaz. Fark görürseniz şunlara bakın:

- **Önbellek:** TÜİK yeni veri yayımlamış olabilir. `refresh=True` ile yeniden indirin.
- **Revizyon:** TÜİK eski değerleri sonradan değiştirebilir. `DF_` tablolarında [`revisions()`](checks.md) bunları listeler.
- **Tanım:** Benzer adlı iki tablo farklı bir nüfusu ya da yaş grubunu ölçüyor olabilir.

Fark yine de açıklanmıyorsa [bize bildirin](https://github.com/ardaggec17-byte/tuik/issues).

## `TuikDataWarning` uyarısı ne anlatıyor

TÜİK'in kendi verisinde bir tutarsızlık var; örneğin bir toplam, parçalarının toplamına eşit değil. Tablo yine gelir ve hiçbir değer değiştirilmez. Uyarıda adı geçen yıla ya da satıra dikkat edin.

## Aradığım veri çıkmıyor

- Daha kısa ve genel bir kelime deneyin: "konut satış istatistikleri" yerine "konut satış".
- `tuik.update_catalog()` TÜİK'in en yeni tablo listesini alır (API anahtarı ister).
- TÜİK'in portalındaki bazı Excel tabloları SDMX servisinde yoktur; onlara `tuik` ile ulaşılamaz.

## İnternetsiz çalışır mı

Daha önce indirdiğiniz tablolar için evet. TÜİK'e ulaşılamazsa eski kopya bir uyarıyla döner.

Kopyalar Windows'ta `%LOCALAPPDATA%\tuik\Cache` altındadır. `tuik.clear_cache()` hepsini, revizyon kayıtlarıyla birlikte siler. Yerini değiştirmek için `TUIK_CACHE_DIR` ortam değişkenini kullanın.

## CSV dosyası Excel'de bozuk görünüyor

Varsayılan CSV, Türkçe Excel'e göre yazılır: `;` ayraç ve virgüllü ondalık. İngilizce Excel'de, R'da ya da başka bir programda açacaksanız `csv_format="international"` ekleyin.

## Tezimde kullanabilir miyim

Evet. TÜİK, kaynak gösterilmek şartıyla yayımladığı verilerin kullanılmasına izin verir. `tuik.cite(df)` hazır bir kaynak metni yazar; ayrıntılar [Veri notları ve atıf](notes.md) sayfasında.
