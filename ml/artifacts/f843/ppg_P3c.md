# Faz 7-R - Model vs gnubg 0-ply (kupsuz para oyunu)

R-D oncesi **taban**. Eslestirilmis zar + renk takasi: ayni zar dizisi
bir kez biz beyaz, bir kez biz siyah oynanir; zar sansi iki kolda aynidir.

Model: `ml\runs\f843\P3c_gammon\model.onnx`
Yol: `policy`
gnubg: **0-ply**

| Olcum | Deger |
|---|---|
| Oyun | 2000 (1000 cift) |
| Paralel surec | 2 |
| Kazanma | 1001/2000 (0.5005) |
| **ppg** | **-0.0135** |
| ppg %95 GA | [-0.0735; +0.0465] |
| ppg standart hata | 0.0308 |
| Eslestirilmis fark (beyaz+siyah) | -0.0270 |
| Eslestirilmis fark %95 GA | [-0.1350; +0.0790] |
| Oyun basina ply | 55.9 |
| Bitmeyen oyun | 0 (0.0000) |
| Denetim noktasindan gelen cift | 0 |

**Yorum.** ppg > 0 ise model gnubg 0-ply'i yeniyor demektir. Eslestirilmis fark, ayni zar dizisinin iki renginin toplamidir; zar gurultusunu iptal ettigi icin **daha dar** bir GA verir.

