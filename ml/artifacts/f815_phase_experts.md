# F8-15 — Faz uzmanlari olcumu

Kontrol: tum egitim kumesi (`all.npz`). Uzmanlar ayni kumenin faz
filtrelenmis hali. Olcum her zaman `val_<grup>.npz` uzerinde.

| Grup | Pozisyon | Kontrol ER | Uzman ER | ER orani | Kontrol top-1 | Uzman top-1 | Tohum | Karar |
|---|---|---|---|---|---|---|---|---|
| contact | 3036 | 0.003808 | 0.003805 | 0.9992 | 0.8443 | 0.8413 | 3 | taban |
| race | 72 | 0.004799 | 0.005114 | 1.0656 | 0.5093 | 0.5556 | 1 | taban |
| other | 6895 | 0.002929 | 0.002926 | 0.9989 | 0.8728 | 0.8744 | 3 | taban |

Yonlendirme: yok (taban ag korunur)
