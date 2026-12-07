# Yaris recetesi karari — a2_ctl vs a2_t3cal

Korpus: `reference_corpus_v3.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `a2_ctl` (3 tohum). Tedavi: `a2_t3cal` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **36** oyun (vaka basina ortalama 9.7).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.007302 | 0.007498 | 1.0269 | +0.000196 | [-0.000167; +0.000795] | hayir |
| contact | 209 | 0.007850 | 0.008174 | 1.0412 | +0.000324 | [-0.000257; +0.001289] | hayir |
| bar | 87 | 0.008011 | 0.008027 | 1.0019 | +0.000015 | [-0.000145; +0.000213] | hayir |
| race | 54 | 0.004037 | 0.004031 | 0.9985 | -0.000006 | [-0.000500; +0.000429] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 5 | 0.001200 | 0.001600 | 1.3333 |
| altinda (oyun sonu) | 47 | 0.004255 | 0.004206 | 0.9883 |
| ustunde (uzun yaris) | 2 | 0.006000 | 0.006000 | 1.0000 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **0.2%**
- Karar: **receteye-girmez**
- Gerekce: yaris fazi kazanci yetersiz (0.2% < 10%)
