# Yaris recetesi karari — long vs f821

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `long` (3 tohum). Tedavi: `f821` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **15** oyun (vaka basina ortalama 23.3).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.006873 | 0.007452 | 1.0842 | +0.000579 | [-0.000605; +0.002709] | hayir |
| contact | 208 | 0.007559 | 0.009341 | 1.2357 | +0.001782 | [-0.000033; +0.005132] | hayir |
| bar | 83 | 0.006305 | 0.006498 | 1.0306 | +0.000193 | [-0.000528; +0.000389] | hayir |
| race | 59 | 0.005254 | 0.002136 | 0.4065 | -0.003119 | [-0.005318; -0.000868] | evet |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.006424 | 0.000667 | 0.1038 |
| altinda (oyun sonu) | 48 | 0.004986 | 0.002472 | 0.4958 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **59.4%**
- Karar: **receteye-girer**
- Gerekce: toplam ER kotulesmedi, yaris fazi 59.4% iyilesti
