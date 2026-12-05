# Yaris recetesi karari — f819 vs f820

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `f819` (3 tohum). Tedavi: `f820` (3 tohum).
Bootstrap birimi: **oyun (kume)**. Kume sayisi: **15** oyun (vaka basina ortalama 23.3).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.008632 | 0.008094 | 0.9377 | -0.000538 | [-0.003267; +0.001082] | hayir |
| contact | 208 | 0.010460 | 0.009412 | 0.8998 | -0.001048 | [-0.004482; +0.001115] | hayir |
| bar | 83 | 0.007811 | 0.007888 | 1.0098 | +0.000076 | [-0.004778; +0.002704] | hayir |
| race | 59 | 0.003345 | 0.003740 | 1.1182 | +0.000395 | [-0.000917; +0.002230] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.003273 | 0.003424 | 1.0463 |
| altinda (oyun sonu) | 48 | 0.003361 | 0.003813 | 1.1343 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **-11.8%**
- Karar: **receteye-girmez**
- Gerekce: yaris fazi kazanci yetersiz (-11.8% < 10%)
