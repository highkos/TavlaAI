# F8-15 — Faz uzmanlari olcumu

Kontrol kosusu: `raceall` (tum egitim kumesi). Uzmanlar ayni kumenin faz
filtrelenmis hali. Olcum her zaman `val_<grup>.npz` uzerinde.

| Grup | Pozisyon | Kontrol ER | Uzman ER | ER orani | Kontrol top-1 | Uzman top-1 | Tohum | Karar |
|---|---|---|---|---|---|---|---|---|
| contact | 3036 | 0.003500 | 0.003685 | 1.0529 | 0.8483 | 0.8457 | 3 | taban |
| race | 1000 | 0.003236 | 0.003603 | 1.1133 | 0.5283 | 0.5280 | 3 | taban |
| other | 6895 | 0.002673 | 0.002750 | 1.0287 | 0.8777 | 0.8778 | 3 | taban |

Yonlendirme: yok (taban ag korunur)

## Kosu bazinda dokum

Her kosu, **kontrol** kosusuna karsi ayri ayri. Kontrolun kendisi de
listelenir: o satir iki kontrol arasindaki farki, yani **veri**
etkisini gosterir (uzmanlasma etkisi degil).

| Kosu | Grup | Kontrol ER | Uzman ER | ER orani | Uzman top-1 | Tohum | Not |
|---|---|---|---|---|---|---|---|
| contact | contact | 0.003500 | 0.003685 | 1.0529 | 0.8457 | 3 |  |
| control | contact | 0.003500 | 0.003434 | 0.9810 | 0.8542 | 3 |  |
| control | race | 0.003236 | 0.006747 | 2.0847 | 0.2600 | 3 |  |
| control | other | 0.002673 | 0.002591 | 0.9692 | 0.8798 | 3 |  |
| other | other | 0.002673 | 0.002750 | 1.0287 | 0.8778 | 3 |  |
| race | race | 0.003236 | 0.003603 | 1.1133 | 0.5280 | 3 |  |
