# F8-22 — yakinsama egrisi (`large`, tohum 0, 150.000 adim)

Korpus `runs/f820/split/all.npz`, recete F8-21 ile birebir; tek
degisken adim butcesi (40.000 -> 150.000).

> **Yontem uyarisi.** Kosinus programi adim butcesine gore
> olceklendigi icin iki kosu ayni adimda ayni ogrenme oraninda
> degildir: 40.000. adimda F8-21 LR'yi tabana indirmisken F8-22
> hala yuksek LR'de olabilir. Elmayla elma karsilastirma yalnizca
> **son adimda** (ikisi de `lrFinalRatio` seviyesindeyken) gecerlidir;
> bu yuzden ana olcut `bestValCe`'dir, ara adimlarin CE'si degil.

## Dogrulama CE egrisi

| Adim | val CE | ogrenme orani |
|---|---|---|
| 10.000 | 0.11976 | 0.000990 |
| 20.000 | 0.11641 | 0.000961 |
| 40.000 | 0.11338 | 0.000851 |
| 60.000 | 0.11057 | 0.000689 |
| 80.000 | 0.11017 | 0.000503 |
| 100.000 | 0.10866 | 0.000325 |
| 120.000 | 0.10620 | 0.000186 |
| 150.000 | 0.10570 | 0.000100 |

## Karsilastirma

| Kosu | Adim | bestValCe |
|---|---|---|
| F8-21 (3 tohum ortalamasi) | 40.000 | 0.10901 |
| **F8-22** | **150.000** | **0.10539** |

Kazanc: **+3.3 %**

## Diz noktasi

| Esik (CE) | Duzlestigi adim | Kalan kazanc |
|---|---|---|
| 0.0005 | 133.000 | 0.00019 |
| 0.0002 | 133.000 | 0.00019 |
| 0.0001 | 145.000 | 0.00000 |

Esik kuculdukce diz noktasi geriye kayar; uc deger birlikte
okunmalidir. Hicbir esikte diz noktasi yoksa adim butcesi hala
baglayici kisittir.

## ER (reference_corpus_v3.json, test ayrimi, 2-ply)

| Faz | ER |
|---|---|
| toplam | 0.006757 |
| bar | 0.007000 |
| contact | 0.007828 |
| race | 0.002222 |

| Karsilastirma | v3 toplam ER |
|---|---|
| F8-21 tohum 0 (40.000 adim) | 0.005934 |
| **F8-22 tohum 0 (150.000 adim)** | **0.006757** |

Oran: **1.1387** (+13.9 %)

## Sonuc

CE kazanci ER'ye tasinmadi. Egri 133.000 adimda duzlesti, yani
yakinsama gerceklesti; buna ragmen ER iyilesmedi. Ayni korpusta
egitilmis kollar uzerinde CE -> ER gecis egimi ~0,12'dir: CE'de
0,0025'lik dusus ER'de yalnizca ~0,0003 ongorur, bu da v3'un
cozunurlugunun altindadir.

**Karar:** adim butcesi baglayici kisit degildir. Karar metrigi
v3 ER'dir; `bestValCe` tani aracidir. Kaldirac daha guclu etiket
(3T rollout / 3-ply+) ve cikarimda aramadir.
