# F8-25.3 pilotu -- etiket derinligi (2-ply vs 4-ply)

gnubg `hint` protokolu; `eval` 2-ply'den derine inemez (F6-32).

## Karar

| olcut | esik | olculen | gecti |
|---|---|---|---|
| `mean(loss2vs4)` | >= 0.00443 | **0.00045** | hayir |
| `mean(distL1)` | >= 0.050 | **0.01240** | hayir |

**Karar: KAPALI**

## Genel

| olcum | deger |
|---|---|
| vaka | 60 (kullanilabilir 60, atlanan 0) |
| `loss` ortalama | 0.00045 |
| `loss` medyan | 0.00000 |
| `loss` p90 | 0.00000 |
| `loss` maks | 0.01600 |
| `absDiffBest` ortalama | 0.01045 |
| `maxAbsDiff` ortalama | 0.01815 |
| `distL1` ortalama | 0.01240 |
| `distL1` p90 | 0.02930 |
| en iyi hamle uyumu | 0.9167 |
| uyusmayan vaka | 5 / 60 |
| eslesmeyen hamle (2-ply) | 0 |
| eslesmeyen hamle (4-ply) | 0 |

## Faz bazinda

| faz | vaka | `loss` ort | `loss` p90 | `absDiffBest` | `distL1` | uyum |
|---|---|---|---|---|---|---|
| bar | 20 | 0.00055 | 0.00020 | 0.01660 | 0.01990 | 0.9000 |
| contact | 20 | 0.00080 | 0.00000 | 0.01395 | 0.01650 | 0.9500 |
| race | 20 | 0.00000 | 0.00000 | 0.00080 | 0.00080 | 0.9000 |
