# Örnekler

Kopyalayıp çalıştırabileceğiniz kısa kodlar. Çıktılar 16 Aralık 2026'da TÜİK'ten alındı; siz çalıştırdığınızda daha yeni sayılar gelebilir. Grafikler için `pip install matplotlib` gerekir.

## Enflasyon grafiği

[API anahtarı](api-key.md) ister.

```python
import matplotlib.pyplot as plt
import tuik

df = tuik.get("inflation", start="2020-01")
df.plot(x="date", y="annual_change", title="Yıllık enflasyon (%)", legend=False)
plt.show()
```

![Ocak 2020'den bu yana yıllık enflasyon](img/inflation.png)

## Enflasyon ile işsizliği yan yana koymak

İki tabloda da `date` sütunu olduğu için tek satırla birleşirler. [API anahtarı](api-key.md) ister.

```python
import tuik

enflasyon = tuik.get("inflation", start="2024-01")
issizlik = tuik.get("unemployment", start="2024-01")
df = enflasyon.merge(issizlik, on="date")
print(df[["date", "annual_change", "unemployment_rate_sa"]].tail(3))
```

| date | annual_change | unemployment_rate_sa |
|---|---|---|
| 2026-08-01 | 31.51 | 7.8 |
| 2026-09-01 | 29.73 | 8.4 |
| 2026-10-01 | 29.77 | 8.3 |

`_sa`, mevsim etkisinden arındırılmış demektir.

## Bir ilden en çok nereye göç ediliyor

```python
import tuik

df = tuik.get("migration", origin="Adana", start=2025)
print(df.nlargest(5, "migrants")[["destination", "migrants"]])
```

| destination | migrants |
|---|---|
| İstanbul | 6070 |
| Mersin | 5725 |
| Ankara | 3485 |
| Hatay | 3207 |
| Osmaniye | 3086 |

## En yaşlı iller

```python
import tuik

df = tuik.get("population_indicators", province="all", start=2025)
iller = df[df["level"] == "province"]  # Türkiye satırını çıkar
print(iller.nlargest(5, "median_age")[["province", "median_age"]])
```

| province | median_age |
|---|---|
| Sinop | 44.0 |
| Giresun | 43.5 |
| Kastamonu | 43.3 |
| Balıkesir | 42.7 |
| Artvin | 42.5 |

Ortanca yaş 44 demek, nüfusun yarısı 44 yaşından büyük demektir.

## İl haritası

`pip install "tuik[geo]"` gerekir.

```python
import matplotlib.pyplot as plt
import tuik

goc = tuik.get("migration_summary", province="all", start=2025)
harita = tuik.province_shapes().merge(goc)
harita.plot("net_migration_rate", cmap="RdBu", legend=True, figsize=(12, 5))
plt.axis("off")
plt.show()
```

![İllere göre net iç göç hızı haritası](https://raw.githubusercontent.com/ardaggec17-byte/tuik/main/examples/net_migration_map.png)

Görseldeki daha ayrıntılı haritanın kodu: [net_migration_map.py](https://github.com/ardaggec17-byte/tuik/blob/main/examples/net_migration_map.py).

## Bir ismin yıllar içindeki sırası

```python
import tuik

df = tuik.get("baby_names", sex="female")
print(df[df["name"] == "Defne"][["year", "rank", "count"]])
```

| year | rank | count |
|---|---|---|
| 2022 | 3 | 6819 |
| 2023 | 3 | 6883 |
| 2024 | 1 | 7447 |
| 2025 | 2 | 7716 |

TÜİK yalnızca ilk 30 sırayı yayımlar. İsim bir yılın listesinde yoksa o yıl satırı da olmaz; bu, kimseye o ismin verilmediği anlamına gelmez.

## Birçok tabloyu bir klasöre indirmek

```python
import tuik

tuik.download(["births", "deaths", "marriages", "divorces"], "veri", format="xlsx")
```

Yarıda kalırsa aynı satırı yeniden çalıştırın; inmiş dosyalar atlanır.
