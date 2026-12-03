# F8-16 — Yaris korpusunun genel ER'ye etkisi

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `long` (3 tohum). Tedavi: `raceall_v2` (3 tohum).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.006873 | 0.013270 | 1.9306 | +0.006396 | [+0.003488; +0.009913] | evet |
| contact | 208 | 0.007559 | 0.012125 | 1.6040 | +0.004566 | [+0.001466; +0.007583] | evet |
| bar | 83 | 0.006305 | 0.014538 | 2.3057 | +0.008233 | [+0.004004; +0.013056] | evet |
| race | 59 | 0.005254 | 0.015520 | 2.9538 | +0.010266 | [-0.001079; +0.024910] | hayir |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.006424 | 0.004939 | 0.7689 |
| altinda (oyun sonu) | 48 | 0.004986 | 0.017944 | 3.5989 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **evet**
- Yaris fazi kazanci: **-195.4%**
- Karar: **receteye-girmez**
- Gerekce: toplam ER anlamli kotulesti (fark +0.006396, GA [+0.003488; +0.009913])
