# Yaris recetesi karari — v3ctl vs v3

Korpus: `reference_corpus_v3.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `v3ctl` (3 tohum). Tedavi: `v3` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **36** oyun (vaka basina ortalama 9.7).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.007021 | 0.006351 | 0.9046 | -0.000670 | [-0.001624; +0.000191] | hayir |
| contact | 209 | 0.008785 | 0.007319 | 0.8332 | -0.001466 | [-0.002658; -0.000359] | evet |
| bar | 87 | 0.006004 | 0.006360 | 1.0593 | +0.000356 | [-0.001229; +0.001906] | hayir |
| race | 54 | 0.001833 | 0.002593 | 1.4141 | +0.000759 | [-0.000478; +0.002261] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 5 | 0.002800 | 0.002133 | 0.7619 |
| altinda (oyun sonu) | 47 | 0.001539 | 0.002582 | 1.6774 |
| ustunde (uzun yaris) | 2 | 0.006333 | 0.004000 | 0.6316 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **-41.4%**
- Karar: **receteye-girmez**
- Gerekce: yaris fazi kazanci yetersiz (-41.4% < 10%)
