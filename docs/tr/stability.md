# Neler değişmeyecek

1.0 sürümünden itibaren `tuik` ile yazdığınız kod, sonraki bütün 1.x sürümlerinde çalışmaya devam eder. 1.0'dan 1.5'e geçmek güvenlidir; kodunuzu yalnızca ilk sayının değiştiği bir sürüm, örneğin 2.0, bozabilir.

## Söz neleri kapsıyor

- [Fonksiyon listesindeki](reference.md) **fonksiyonlar** ve argümanlarının adları
- `births` ve `inflation` gibi **veri seti kimlikleri**
- Hazır veri setlerinin **sütunları** ve `never_married`, `country` gibi kategori adları
- **`DF_` tablolarının sabit sütunları:** `period`, `date`, `is_total`, `value` ve `status`
- `TuikAuthError` gibi **hatalar ve uyarılar**
- `df.attrs` içindeki **kaynak bilgisi:** `source`, `source_url`, `retrieved_at` ve `tuik_version`
- **Ortam değişkenleri:** `TUIK_API_KEY`, `TUIK_CACHE_DIR` ve `TUIK_PROGRESS`

## Neler değişebilir

- **Sayılar.** TÜİK verilerini revize eder ve yeni dönemler ekler. `tuik`, TÜİK'in bugün yayımladığını getirir; bir kopya saklamak için `save=` kullanın.
- **`DF_` tabloları.** Kimliklerini, kategorilerini ve diğer sütunlarını TÜİK belirler; değiştirebilir ya da kaldırabilir.
- **Yenilikler.** Bir ara sürüm yeni fonksiyon, argüman, veri seti ya da bir tabloya yeni sütun ekleyebilir. Sütunları sırasıyla değil, adıyla seçin.
- **Argümanların sırası.** Adlarını yazın: `tuik.births(province="Ankara")`.
- **Ekrana yazılan metinler**, mesajların ifadesi, önbellekteki dosyalar ve fonksiyon listesinde olmayan bütün modüller ve adlar.

## Bir şey nasıl kaldırılır

1. Bir ara sürüm onu "kullanımdan kalkıyor" diye işaretler. Çalışmaya devam eder ve yerine ne kullanacağınızı söyleyen bir `FutureWarning` gösterir.
2. **En az 6 ay** böyle kalır.
3. Ancak ilk sayının değiştiği bir sürümde kaldırılır ve [sürüm notlarına](changelog.md) yazılır.

Tek bir istisna var. TÜİK bir veri setini yayımlamayı bırakır ya da içeriğini değiştirirse `tuik` onu eski haliyle sürdüremez. Ne olduğu o zaman sürüm notlarında açıklanır.

## Python sürümleri

Eski bir Python sürümünün desteği, ancak Python'un kendisi o sürümü desteklemeyi bıraktıktan sonra kalkar. Bu bir ara sürümde olabilir; `pip` o zaman size Python sürümünüzle çalışan son `tuik`'i kurmaya devam eder.
