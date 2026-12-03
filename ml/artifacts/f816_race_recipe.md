# F8-16 — Yaris korpusunun genel ER'ye etkisi

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `long` (3 tohum). Tedavi: `raceall` (3 tohum).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.006873 | 0.007822 | 1.1380 | +0.000949 | [-0.000672; +0.002926] | hayir |
| contact | 208 | 0.007559 | 0.008814 | 1.1660 | +0.001255 | [-0.000252; +0.003107] | hayir |
| bar | 83 | 0.006305 | 0.006434 | 1.0204 | +0.000129 | [-0.001032; +0.001743] | hayir |
| race | 59 | 0.005254 | 0.006277 | 1.1946 | +0.001023 | [-0.005531; +0.011452] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.006424 | 0.002182 | 0.3396 |
| altinda (oyun sonu) | 48 | 0.004986 | 0.007215 | 1.4471 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **hayir**
- Yaris fazi kazanci: **-19.5%**
- Karar: **receteye-girmez**
- Gerekce: yaris fazi kazanci yetersiz (-19.5% < 10%)
