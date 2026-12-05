# Yaris recetesi karari — long vs f819

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `long` (3 tohum). Tedavi: `f819` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **15** oyun (vaka basina ortalama 23.3).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.006873 | 0.008632 | 1.2559 | +0.001759 | [-0.000550; +0.005704] | hayir |
| contact | 208 | 0.007559 | 0.010460 | 1.3837 | +0.002901 | [-0.000327; +0.008678] | hayir |
| bar | 83 | 0.006305 | 0.007811 | 1.2389 | +0.001506 | [+0.000257; +0.004083] | evet |
| race | 59 | 0.005254 | 0.003345 | 0.6366 | -0.001910 | [-0.004263; +0.000430] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.006424 | 0.003273 | 0.5094 |
| altinda (oyun sonu) | 48 | 0.004986 | 0.003361 | 0.6741 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **36.3%**
- Karar: **receteye-girer**
- Gerekce: toplam ER kotulesmedi, yaris fazi 36.3% iyilesti
