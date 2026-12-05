# Yaris recetesi karari — v3 vs v3

Korpus: `reference_corpus_v3.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `v3` (3 tohum). Tedavi: `v3` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **36** oyun (vaka basina ortalama 9.7).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.007527 | 0.006351 | 0.8439 | -0.001175 | [-0.002266; -0.000289] | evet |
| contact | 209 | 0.008845 | 0.007319 | 0.8274 | -0.001526 | [-0.002791; -0.000472] | evet |
| bar | 87 | 0.006632 | 0.006360 | 0.9590 | -0.000272 | [-0.003074; +0.001707] | hayir |
| race | 54 | 0.003864 | 0.002593 | 0.6709 | -0.001272 | [-0.005203; +0.000842] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 5 | 0.000267 | 0.002133 | 8.0000 |
| altinda (oyun sonu) | 47 | 0.004241 | 0.002582 | 0.6087 |
| ustunde (uzun yaris) | 2 | 0.004000 | 0.004000 | 1.0000 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **32.9%**
- Karar: **receteye-girer**
- Gerekce: toplam ER kotulesmedi, yaris fazi 32.9% iyilesti
