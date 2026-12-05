# Yaris recetesi karari — long vs f820

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `long` (3 tohum). Tedavi: `f820` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **15** oyun (vaka basina ortalama 23.3).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.006873 | 0.008094 | 1.1776 | +0.001221 | [-0.000565; +0.002819] | hayir |
| contact | 208 | 0.007559 | 0.009412 | 1.2451 | +0.001853 | [-0.000156; +0.004512] | hayir |
| bar | 83 | 0.006305 | 0.007888 | 1.2510 | +0.001582 | [-0.000705; +0.004565] | hayir |
| race | 59 | 0.005254 | 0.003740 | 0.7118 | -0.001514 | [-0.004362; +0.002113] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.006424 | 0.003424 | 0.5330 |
| altinda (oyun sonu) | 48 | 0.004986 | 0.003813 | 0.7646 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **28.8%**
- Karar: **receteye-girer**
- Gerekce: toplam ER kotulesmedi, yaris fazi 28.8% iyilesti
