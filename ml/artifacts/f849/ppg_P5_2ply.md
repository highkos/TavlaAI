# Faz 7-R - Model vs gnubg 2-ply (kupsuz para oyunu)

R-D oncesi **taban**. Eslestirilmis zar + renk takasi: ayni zar dizisi
bir kez biz beyaz, bir kez biz siyah oynanir; zar sansi iki kolda aynidir.

Model: `ml\runs\f846\P5_gammon\model.onnx`
Yol: `policy`
gnubg: **2-ply**

| Olcum | Deger |
|---|---|
| Oyun | 2000 (1000 cift) |
| Paralel surec | 2 |
| Kazanma | 915/2000 (0.4575) |
| **ppg** | **-0.1220** |
| ppg %95 GA | [-0.1815; -0.0635] |
| ppg standart hata | 0.0303 |
| Eslestirilmis fark (beyaz+siyah) | -0.2440 |
| Eslestirilmis fark %95 GA | [-0.3520; -0.1370] |
| Oyun basina ply | 56.7 |
| Bitmeyen oyun | 0 (0.0000) |
| Denetim noktasindan gelen cift | 0 |

**Yorum.** ppg > 0 ise model gnubg 2-ply'i yeniyor demektir. Eslestirilmis fark, ayni zar dizisinin iki renginin toplamidir; zar gurultusunu iptal ettigi icin **daha dar** bir GA verir.

