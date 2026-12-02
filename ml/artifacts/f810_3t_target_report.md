# F8-10 — 3T rollout'u egitim hedefi olarak kullanma

**Karar:** `3t-accepted` — search1 eslesmis fark GA sifiri disliyor ve 3T lehine; policy/value kotulesmedi

## Soru

Politika kafasinin liste-bazli hedefi gnubg 2-ply equity yerine 3T rollout equity'si olursa olculen ER duser mu?

## Veri

- `ml/runs/f810_8k/policy_8k.npz`
- 8000 pozisyon, 179173 aday (ortalama 22.4)
- etiketlenemeyen aday orani (gnubg `hint` listelemedi): 0.629
- etiketleme suresi: 12.6 saat (8 shard, paralel)

## Egitim (tek degisen parametre: `--target-source`)

| kol | hedef | son kayip | top1 | deger MSE |
|---|---|---|---|---|
| `arm_gnubg` | gnubg 2-ply equity | 0.067003 | 0.8846 | 0.012327 |
| `arm_3t` | 3T rollout equity | 0.027509 | 0.7652 | 0.005109 |

`arm_3t`'nin egitim kaybi **daha dusuk** — ama bu beklenen bir yanilgi:
3T hedefi, ayni deger agindan uretildigi icin politika kafasinin
ogrenebilecegi kadariyla **tutarli**; gnubg etiketi ise daha yuksek
varyansli ve kismen **erisilemez** (ag 2-ply aramayi taklit edemez).
Dusuk egitim kaybi, dusuk ER demek degildir.

## Olcum

Korpus `ml/artifacts/reference_corpus_v2.json`, n=1000, hakem gnubg 2-ply equity.

| yol | gnubg hedefi | 3T hedefi | fark (gnubg−3t) | %95 GA | anlamli |
|---|---|---|---|---|---|
| `policy` | 0.01791 | 0.01680 | +0.00112 | [-0.00246; +0.00512] | hayir |
| `value` | 0.02823 | 0.02527 | +0.00296 | [-0.00010; +0.00633] | hayir |
| `search1` | 0.01991 | 0.01687 | +0.00304 | [+0.00088; +0.00522] | **evet** |

Eslesmis bootstrap, 10000 yeniden ornekleme, tohum 20261205.

## Sinirlar (kayitta tutulmasi gereken karisitrici)

Iki kol **ayni aday kumesini** goruyor ama **ayni sayida etiketi** gormuyor:
gnubg `hint` her adayi listelemedigi icin adaylarin %62.9'unda
`cand_equity` `nan` ve `train_policy_head` bunlari maskeliyor. Yani
`arm_gnubg` adaylarin yalnizca **%37.1'i** uzerinde egitildi, `arm_3t` ise
**%100'u** uzerinde (`cand_3t` yogun). Bu fark 3T lehine bir avantajdir ve
sonucun bir kismini aciklayabilir; ancak gercek uretim kosulunda da ayni
asimetri gecerli olacagi icin (gnubg etiketi her zaman seyrek olacak)
karar kurali bu kosulu oldugu gibi kabul eder.

Ikinci sinir: 3T hedefi **ayni deger agindan** uretiliyor, dolayisiyla
`arm_3t` kendi deger aginin yapragina dogru egitiliyor. Bu bir
**kendine referans** dongusudur; deger agi zayifsa 3T hedefi de zayiftir.
F8-12 (deger kafasi hedefi) bu yuzden 3T'den **once** gelmeliydi;
bu kosuda 3T'nin kazanmasi deger aginin yeterince iyi oldugunu gosterir
ama tavanini da o belirler.

## Karar kurali (olcumden ONCE sabitlendi)

- Birincil: `search1 ER`
- Test: eslesmis bootstrap, 10000 yeniden ornekleme, tohum 20261205, %95 GA
- Kabul: GA sifiri disliyor VE ortalama fark (gnubg - 3t) > 0
- Ret: GA sifiri iceriyor VEYA ortalama fark <= 0
- Koruma: policy ve value ER'leri 3T kolunda anlamli sekilde kotulesmemeli

Koruma kosulu saglandi mi: **evet**

## Sonuc

3T hedefi gnubg etiketinden **daha iyi**. `--target-source` varsayilani
`auto` yapildi: veri kumesinde `cand_3t` varsa `3t`, yoksa `gnubg`.
`auto` secildi cunku yalnizca gnubg etiketi tasiyan eski veri kumeleri
sessizce `gnubg` yoluna dusmeli; acik `--target-source 3t` istegi ise
`cand_3t` yoksa hata verir. F8-12 (deger kafasi hedefi) 3T hedefiyle
yurutulmeli.
