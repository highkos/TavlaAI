# Yaris recetesi karari — a1_ctl vs a1_t3cal

Korpus: `reference_corpus_v3.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `a1_ctl` (3 tohum). Tedavi: `a1_t3cal` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **36** oyun (vaka basina ortalama 9.7).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.011935 | 0.012220 | 1.0239 | +0.000285 | [-0.000163; +0.000782] | hayir |
| contact | 209 | 0.009914 | 0.010000 | 1.0087 | +0.000086 | [-0.000439; +0.000595] | hayir |
| bar | 87 | 0.009663 | 0.009893 | 1.0238 | +0.000230 | [-0.000174; +0.000681] | hayir |
| race | 54 | 0.023420 | 0.024562 | 1.0488 | +0.001142 | [-0.000483; +0.004014] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 5 | 0.003400 | 0.003467 | 1.0196 |
| altinda (oyun sonu) | 47 | 0.026248 | 0.027518 | 1.0484 |
| ustunde (uzun yaris) | 2 | 0.007000 | 0.007833 | 1.1190 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **-4.9%**
- Karar: **receteye-girmez**
- Gerekce: yaris fazi kazanci yetersiz (-4.9% < 10%)
