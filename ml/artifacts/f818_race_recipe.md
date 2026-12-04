# F8-16 — Yaris korpusunun genel ER'ye etkisi

Korpus: `reference_corpus_v2.json`, bolunme `test`, gnubg 2-ply.
Kontrol: `long` (3 tohum). Tedavi: `raceall_v4` (3 tohum).

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.006873 | 0.013133 | 1.9108 | +0.006260 | [+0.002774; +0.011095] | evet |
| contact | 208 | 0.007559 | 0.011841 | 1.5665 | +0.004282 | [+0.001181; +0.007311] | evet |
| bar | 83 | 0.006305 | 0.011703 | 1.8561 | +0.005398 | [+0.001606; +0.009406] | evet |
| race | 59 | 0.005254 | 0.019701 | 3.7495 | +0.014446 | [+0.000367; +0.038537] | evet |

## Tani — pip penceresi

Yaris korpusu ureteci pip'i `[30, 150]` araliginda tutar; bu
pencerenin disindaki yaris pozisyonlari egitimde gorulmez. Asagidaki tablo yalnizca `race` fazini sayar.

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde | 11 | 0.006424 | 0.010333 | 1.6085 |
| altinda (oyun sonu) | 48 | 0.004986 | 0.021847 | 4.3816 |

## Karar

Kural (kosudan once sabit): Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

- Toplam ER kotulesti mi: **evet**
- Yaris fazi kazanci: **-274.9%**
- Karar: **receteye-girmez**
- Gerekce: toplam ER anlamli kotulesti (fark +0.006260, GA [+0.002774; +0.011095])
