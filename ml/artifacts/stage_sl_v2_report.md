# F8-04 — korpus v2: yarış çeşitliliği ve etiket derinliği

**Tarih:** 2026-11-28. **Durum:** ölçüm raporu.

## 1. Karar kuralı (koşudan önce sabit)

Kabul: ortalama contact ER **< 0.006980** (temel) **ve** yarış ER **< 0.012188** (temel). Aksi hâlde Adım B kapalı kalır ve `DEFAULT_MODEL` değişmez.

## 2. Ölçümler (A2 paneli, 229 vaka, gnubg 2-ply)

| model | tohum | contact ER | contact eşleşme | yarış ER | yarış eşleşme |
|---|---|---|---|---|---|
| **temel** `capacity_rd/large/seed0` | — | **0.006980** | 0.7718 | **0.012188** | 0.6500 |
| `mp100_2ply` | 0 | 0.008329 | 0.7785 | 0.013925 | 0.6375 |
| `mp100_2ply` | 1 | 0.006819 | 0.7852 | 0.011675 | 0.6750 |
| `mp100_2ply` | 2 | 0.012617 | 0.7315 | 0.012175 | 0.6250 |
| `d12k_3ply` | 0 | 0.007685 | 0.7248 | 0.013062 | 0.6125 |
| `d12k_3ply` | 1 | 0.007946 | 0.7315 | 0.015100 | 0.6625 |
| `d12k_3ply` | 2 | 0.008463 | 0.7584 | 0.014663 | 0.6500 |
| `d12k_2ply` | 0 | 0.010181 | 0.7450 | 0.010462 | 0.6875 |
| `d12k_2ply` | 1 | 0.009872 | 0.7450 | 0.013225 | 0.6750 |
| `d12k_2ply` | 2 | 0.008913 | 0.7651 | 0.015025 | 0.6375 |

### Ortalamalar

| korpus | n | contact ER | contact eşleşme | yarış ER | yarış eşleşme | karar |
|---|---|---|---|---|---|---|
| `mp100_2ply` | 3 | 0.009255 | 0.7651 | 0.012592 | 0.6458 | ret |
| `d12k_3ply` | 3 | 0.008031 | 0.7383 | 0.014275 | 0.6417 | ret |
| `d12k_2ply` | 3 | 0.009655 | 0.7517 | 0.012904 | 0.6667 | ret |

## 3. Sonuç

**Hiçbir korpus kabul eşiğini geçmedi.** Adım B (gnubg korpustan SL) kapatılır; `DEFAULT_MODEL` = `ml/runs/capacity_rd/large/seed0/model.onnx` olarak kalır.

