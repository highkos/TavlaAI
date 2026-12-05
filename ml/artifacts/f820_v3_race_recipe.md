# Yaris recetesi karari — v3ctl vs v3

Korpus: `reference_corpus_v3.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `v3ctl` (3 tohum). Tedavi: `v3` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **36** oyun (vaka basina ortalama 9.7).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.007021 | 0.007527 | 1.0720 | +0.000506 | [-0.000793; +0.001903] | hayir |
| contact | 209 | 0.008785 | 0.008845 | 1.0069 | +0.000061 | [-0.001479; +0.001503] | hayir |
| bar | 87 | 0.006004 | 0.006632 | 1.1047 | +0.000628 | [-0.001838; +0.003667] | hayir |
| race | 54 | 0.001833 | 0.003864 | 2.1077 | +0.002031 | [-0.000485; +0.006438] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 5 | 0.002800 | 0.000267 | 0.0952 |
| altinda (oyun sonu) | 47 | 0.001539 | 0.004241 | 2.7558 |
| ustunde (uzun yaris) | 2 | 0.006333 | 0.004000 | 0.6316 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **-110.8%**
- Karar: **receteye-girmez**
- Gerekce: yaris fazi kazanci yetersiz (-110.8% < 10%)
