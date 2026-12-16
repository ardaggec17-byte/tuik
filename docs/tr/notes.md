# Veri notları ve atıf

- 2007'den önce yalnızca sayım yılları vardır (1927, 1935, 1940, …, 1990, 2000); 2007'den itibaren veri yıllıktır. Eksik yıllar doldurulmaz.
- İller tarihseldir: 1927'de 62, 1990'da 73, 2000'den itibaren 81. Eski adlar bugünkü illere eşlenir (İçel → Mersin); kaldırılmış birimler TÜİK'teki adıyla, boş `province_code` ile kalır.
- TÜİK'in kendi rakamları birkaç yerde tutarsızdır (örneğin 1960 Amasya). `tuik` bunları düzeltmez ya da gizlemez; bir kontrol tutmazsa `TuikDataWarning` ile uyarır. TÜİK servisindeki bir değişiklik `TuikResponseError` verir.
- Hata ve uyarı türleri `tuik`'ten içe aktarılabilir: `TuikError` (temel), `TuikConnectionError`, `TuikResponseError`, `TuikAuthError`, `ProvinceNotFoundError`, `TuikDataWarning`.

## Bir sayının kaynağı

Her tablo kaynağını `df.attrs` içinde taşır (`source`, `source_url`, `retrieved_at`, `tuik_version`). pandas `merge` ve `concat` bunları düşürür; bu yüzden `tuik.cite(df)`'i birleştirilmiş tabloya değil, `tuik`'in döndürdüğü tabloya uygulayın.

## Atıf

**Verinin kaynağı olarak TÜİK'i mutlaka belirtin.** TÜİK'in [yasal uyarısı](https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari), kaynak gösterilmek şartıyla yayımlanan verilerin izin almadan kullanılmasına olanak tanır. Bu pakete de atıf yapmanız memnuniyetle karşılanır.

```python
tuik.cite(df)  # bir sonucun TÜİK kaynağı ve indirme tarihi, ayrıca paket
```

Ayrıca bkz. [`CITATION.cff`](https://github.com/ardaggec17-byte/tuik/blob/main/CITATION.cff).

## 1.0'da değişen adlar

0.9 ya da öncesi için yazılmış kodda şunları değiştirmeniz gerekebilir:

| Nerede | Eski | Yeni |
|---|---|---|
| `provinces` | `code`, `name`, `name_upper` | `province_code`, `province`, `province_upper` |
| `international_migration_by_country` | `citizenship` | `country` |
| `age_dependency` | `male_0_14`, `female_0_14`, `share_0_14` (ve diğer yaş grupları) | `age_0_14_male`, `age_0_14_female`, `age_0_14_pct` |
| `sdmx_table()`, `sdmx_info()`, `quality()`, `revisions()` | `dataflow=` | `table=` |
| kaldırılan fonksiyonlar | `datasets()`, `dataset()` | `search()`, `get()` |
