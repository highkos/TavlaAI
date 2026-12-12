# Faz 7-R - Model vs gnubg 2-ply (kupsuz para oyunu)

R-D oncesi **taban**. Eslestirilmis zar + renk takasi: ayni zar dizisi
bir kez biz beyaz, bir kez biz siyah oynanir; zar sansi iki kolda aynidir.

Model: `ml\artifacts\f844\champion_P4.onnx`
Yol: `policy`
gnubg: **2-ply**

| Olcum | Deger |
|---|---|
| Oyun | 2000 (1000 cift) |
| Paralel surec | 2 |
| Kazanma | 906/2000 (0.4530) |
| **ppg** | **-0.1335** |
| ppg %95 GA | [-0.1925; -0.0745] |
| ppg standart hata | 0.0300 |
| Eslestirilmis fark (beyaz+siyah) | -0.2670 |
| Eslestirilmis fark %95 GA | [-0.3730; -0.1610] |
| Oyun basina ply | 56.3 |
| Bitmeyen oyun | 0 (0.0000) |
| Denetim noktasindan gelen cift | 0 |

**Yorum.** ppg > 0 ise model gnubg 2-ply'i yeniyor demektir. Eslestirilmis fark, ayni zar dizisinin iki renginin toplamidir; zar gurultusunu iptal ettigi icin **daha dar** bir GA verir.

