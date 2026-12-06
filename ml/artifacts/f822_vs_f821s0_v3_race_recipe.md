# Yaris recetesi karari — ctl_s0 vs arm

Korpus: `reference_corpus_v3.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `ctl_s0` (1 tohum). Tedavi: `arm` (1 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **36** oyun (vaka basina ortalama 9.7).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.005934 | 0.006757 | 1.1387 | +0.000823 | [-0.000740; +0.002251] | hayir |
| contact | 209 | 0.006876 | 0.007828 | 1.1385 | +0.000952 | [-0.001505; +0.003128] | hayir |
| bar | 87 | 0.005782 | 0.007000 | 1.2107 | +0.001218 | [-0.000657; +0.003235] | hayir |
| race | 54 | 0.002537 | 0.002222 | 0.8759 | -0.000315 | [-0.000785; +0.000038] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 5 | 0.003200 | 0.000800 | 0.2500 |
| altinda (oyun sonu) | 47 | 0.002404 | 0.002298 | 0.9558 |
| ustunde (uzun yaris) | 2 | 0.004000 | 0.004000 | 1.0000 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **12.4%**
- Karar: **receteye-girer**
- Gerekce: toplam ER kotulesmedi, yaris fazi 12.4% iyilesti
