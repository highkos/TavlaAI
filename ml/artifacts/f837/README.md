# F8-37 -- Faz basina siralama karisimi

**Durum:** mekanizma teslim edildi, kazanc **kanitlanmadi**; ply
merdiveni **belirleyici** sonuc verdi.
**Tarih:** F8-36'dan sonra.
**Karar:** `SearchSettings.Strength` faz agirliklarini acik tutar
(maliyeti sifir), ama sonuc bir **egilim** olarak kaydedilir, kanit degil.

**Iki ana sonuc:**

1. **Faz basina karisim** (bolum 2-4): yon tutarli (4/4 negatif) ama
   hicbir karsilastirma anlamli degil. Mekanizma tutuldu, kanit yok.
2. **gnubg ply merdiveni** (bolum 7): gnubg'nin **kendi** 1-ply aramasi
   kendi 0-ply'ini 2-ply referansina karsi **gecemiyor** (+0,000393,
   berabere). F8-36'nin "hedef uyusmazligi" aciklamasi boylece
   genellesti: sorun bizim uygulamamiz degil, 1-ply aramanin 2-ply
   hedefe karsi yapisal yetersizligi.
3. **Nerede oldugumuz**: politika kafamiz gnubg'nin kendi 0-ply/1-ply
   degerlendiricisiyle ayni seviyede; bar fazinda **daha iyi**, yaris
   fazinda **daha kotu**. Siradaki is yaris fazi.

## 1. Soru

F8-32/F8-33 tek bir siralama karisimi agirligi (`w = 0,9`) kullaniyordu.
F8-33 optimal agirligin **modele ozgu** oldugunu gosterdi. F8-37 ayni
soruyu **faz** ekseninde sorar: bar / temas / yaris fazlari farkli
agirlik istiyor mu?

Karisim iki kafayi (politika logit'i + deger kafasi) ayni ileri gecisde
kullandigi icin faz basina agirlik **ek maliyet getirmez** -- yalnizca
kok tahtanin fazi bir kez siniflandirilir.

## 2. Tarama (ornek ici, n=1000)

`ml/runs/f832/ref_v3_all.json` onbellegine karsi, `all` bolumunun
tamami. Hucreler faz basina ER; kalin deger satir minimumu.

### Kol L (sampiyon, higgins-value, `cand` + listwise 0,5)

| w | bar | temas | yaris |
|---|---|---|---|
| 0,0 | 0,004468 | 0,009388 | 0,021087 |
| 0,1 | 0,004316 | 0,009065 | 0,019800 |
| 0,2 | 0,004216 | 0,008910 | 0,019887 |
| 0,3 | **0,003960** | 0,008290 | 0,019687 |
| 0,4 | 0,004020 | 0,007487 | 0,012873 |
| 0,5 | 0,004556 | 0,007305 | 0,013873 |
| 0,6 | 0,004820 | **0,007195** | 0,013027 |
| 0,7 | 0,004620 | 0,007475 | 0,013933 |
| 0,8 | 0,004572 | 0,007458 | 0,012767 |
| 0,9 | 0,004424 | 0,007782 | **0,005140** |
| 1,0 | 0,004688 | 0,007800 | 0,005713 |

### Kol J (en iyi ham ER, duz simetri, `cand` + listwise 0,5)

| w | bar | temas | yaris |
|---|---|---|---|
| 0,0 | **0,004952** | 0,006803 | 0,013407 |
| 0,1 | 0,005100 | 0,006547 | 0,005760 |
| 0,2 | 0,005072 | 0,006478 | 0,004667 |
| 0,3 | 0,005336 | 0,006423 | 0,004580 |
| 0,4 | 0,005432 | 0,006438 | 0,004780 |
| 0,5 | 0,005196 | 0,006542 | **0,002693** |
| 0,6 | 0,005080 | 0,006372 | 0,003687 |
| 0,7 | 0,005064 | **0,006292** | 0,004073 |
| 0,8 | 0,005164 | 0,006357 | 0,004040 |
| 0,9 | 0,005188 | 0,006520 | 0,004167 |
| 1,0 | 0,005048 | 0,006537 | 0,004020 |

Iki modelin **ortalama** kaybini minimize eden agirliklar:
bar **0,2** / temas **0,6** / yaris **0,9**. Bu degerlerle (ornek ici)
Kol L 0,006546 -> 0,006142, Kol J 0,005834 -> 0,005716.

## 3. Durust protokol: disarida ornekleme

Yukaridaki kazanc **sisirilmis**: agirliklar ayni 1000 vaka uzerinde
secilip ayni 1000 vaka uzerinde olculdu. Tek durust protokol
agirliklari `cal` (n=300) uzerinde **fit edip** `test` (n=350) ve
`all` (n=1000) uzerinde **degerlendirmektir**.

| model | fit (`cal`) | degerlendirme | n | faz agirlikli | duz 0,9 | saf politika |
|---|---|---|---|---|---|---|
| L | 0,2 / 0,5 / 0,9 | `test` | 350 | 0,005423 | 0,006089 | 0,006254 |
| L | 0,2 / 0,5 / 0,9 | `all` | 1000 | 0,006208 | 0,006546 | 0,006709 |
| J | 0,9 / 0,9 / 1,0 | `test` | 350 | 0,006103 | 0,006146 | 0,006046 |
| J | 0,9 / 0,9 / 1,0 | `all` | 1000 | 0,005812 | 0,005834 | 0,005787 |

Esli farklar (bootstrap 4000, negatif = faz agirlikli daha iyi):

| model | degerlendirme | faz agirlikli - duz | faz agirlikli - politika | duz - politika |
|---|---|---|---|---|
| L | `test` | -0,000666 [-0,001997, +0,000460] | -0,000831 [-0,002214, +0,000343] | -0,000166 [-0,000506, +0,000009] |
| L | `all` | -0,000338 [-0,001236, +0,000558] | -0,000501 [-0,001475, +0,000434] | -0,000163 [-0,000443, +0,000095] |
| J | `test` | -0,000043 [-0,000129, +0,000000] | +0,000057 [-0,000317, +0,000446] | +0,000100 [-0,000274, +0,000494] |
| J | `all` | -0,000022 [-0,000074, +0,000023] | +0,000025 [-0,000126, +0,000195] | +0,000047 [-0,000117, +0,000215] |

## 4. Sonuc: tutarli ama anlamsiz

Dort karsilastirmanin dordu de negatif -- yon tutarli. Ama **hepsi**
guven araliginda sifiri iceriyor.

Daha kotusu: **faz basina optimum kararli degil.** Kol J icin `cal`
uzerinde fit edilen agirliklar bar 0,9 / temas 0,9 / yaris 1,0 iken
ayni modelin `all` uzerindeki optimumu bar 0,0 / temas 0,7 / yaris 0,5.
Bu, faz basina optimumun **gurultu** oldugunun dogrudan kanitidir:
`cal` icinde yaris fazi yalnizca ~45 vaka.

Kol L daha kararli (`cal` fit 0,2/0,5/0,9; `all` optimum 0,3/0,6/0,9)
ama onun da kazanci anlamli degil.

**Karar:** mekanizma tutulur -- maliyeti sifir, test edilmis, varsayilan
kapali -- ve `Strength` acik tutar. Ama sonuc **kanitlanmis** sayilmaz;
bagimsiz bir veri kumesinde (tercihen n >= 2000) dogrulanmalidir.

## 5. Uygulama

- `SearchSettings.UsePhaseBlendWeights` (varsayilan `false`),
  `RankBlendWeightBar` / `RankBlendWeightContact` / `RankBlendWeightRace`,
  `RankBlendWeightFor(BoardPhase)`.
- `Default` ve `Reference` dort alani da `false` / `0` tutar -- F8-33
  davranisi birebir korunur.
- `Strength`: `UsePhaseBlendWeights = true`, bar 0,2 / temas 0,6 /
  yaris 0,9.
- `BackgammonSearch.Search` kok tahtanin fazini **bir kez** siniflandirir
  ve `rootBlendWeight` olarak `SearchNode`'a gecirir; yinelemeli cagrilar
  `0f` gecirir (karisim yalnizca kokte uygulanir).
- Faz agirliklari yalnizca `UsePhaseBlendWeights` acikken dogrulanir;
  kapaliyken varsayilan `0` degerleri gecerli olmak zorunda degildir.
- `RankBlendTests`: 7 yeni test -- varsayilan kapali, faz dagitimi,
  `Strength` degerleri, aralik dogrulamasi, temas kokunde ve yaris
  kokunde faz agirliginin gercekten kullanildigi.

Faz etiketleri C# `BoardPhaseClassifier` ile korpusun `phase` alani
arasinda **1000/1000** ve **650/650** uyusuyor: iki tanim ayni.

## 6. Dosyalar

- `phase_blend.py` -- disarida ornekleme betigi
- `phase_blend_L.json`, `phase_blend_J.json` -- `cal` -> `test`
- `phase_blend_L_all.json`, `phase_blend_J_all.json` -- `cal` -> `all`
- `ply_ladder.py`, `ladder.json` -- gnubg ply merdiveni (bkz. bolum 7)

## 7. gnubg ply merdiveni -- belirleyici sonuc

F8-36'nin aciklamasi: bizim `search1`'imiz derinlik olarak gnubg
**1-ply**'a karsilik gelir, olcum ise gnubg **2-ply** referansina karsi
yapiliyor. Politika kafasi gnubg 2-ply'nin *secimini* dogrudan taklit
ettigi icin 0-ply politika 1-ply aramayi geciyor.

`ply_ladder.py` bunu dogrudan test eder: gnubg'nin **kendi** secimini
0/1/2-ply'da 2-ply referansina karsi olcer. `gnubg2` referansin
kendisidir ve tam 0 ER vermeli -- kosumun tutarlilik kontrolu (verdi).

### 7.1 Sonuc (n=1000, `all`)

| yol | ER | 95% GA | tam eslesme | bar | temas | yaris |
|---|---|---|---|---|---|---|
| gnubg0 | 0,006912 | [0,005689, 0,008238] | 0,773 | 0,008100 | 0,007903 | 0,000967 |
| gnubg1 | 0,007305 | [0,005726, 0,009048] | 0,774 | 0,006176 | 0,009288 | 0,001253 |
| gnubg2 | 0,000000 | [0, 0] | 1,000 | 0,000000 | 0,000000 | 0,000000 |

Esli fark `gnubg1 - gnubg0` = **+0,000393 [-0,001443, +0,002380] -- berabere.**

**gnubg'nin kendi 1-ply aramasi, 2-ply referansina karsi kendi 0-ply
degerlendiricisini gecmiyor.** Bu, F8-36'nin aciklamasini yalnizca
dogrulamakla kalmiyor, **genellestiriyor**: sorun bizim uygulamamiz
degil, 1-ply aramanin 2-ply hedefe karsi yapisal olarak kazanc
saglayamamasi.

Faz basina (esli, bootstrap 4000) -- hicbiri anlamli degil:

| faz | n | gnubg1 - gnubg0 | 95% GA | sonuc |
|---|---|---|---|---|
| bar | 250 | -0,001924 | [-0,004688, +0,000732] | berabere |
| temas | 600 | +0,001385 | [-0,001513, +0,004405] | berabere |
| yaris | 150 | +0,000287 | [-0,000313, +0,000960] | berabere |

### 7.2 Biz neredeyiz?

Ayni 1000 vaka uzerinde esli karsilastirma:

| model | yol | vs gnubg0 | vs gnubg1 |
|---|---|---|---|
| L | politika | -0,000203 [-0,001800, +0,001424] berabere | -0,000596 [-0,002453, +0,001143] berabere |
| L | deger | +0,003001 [+0,000041, +0,006631] **kotu** | +0,002608 [-0,000531, +0,006322] berabere |
| J | politika | -0,001125 [-0,002610, +0,000403] berabere | -0,001518 [-0,003387, +0,000295] berabere |
| J | deger | +0,000419 [-0,001896, +0,003234] berabere | +0,000026 [-0,002496, +0,002926] berabere |

**Politika kafamiz gnubg'nin kendi 0-ply ve 1-ply degerlendiricisiyle
istatistiksel olarak ayni seviyede.** Yani 2-ply hedefinden damitma,
gnubg'nin kendi 1-ply aramasinin ulastigindan **daha fazlasini** cikariyor:
hedefin taklidi, hedefin sig bir yeniden insasindan iyi.

Faz basina (politika vs gnubg0):

| model | faz | fark | 95% GA | sonuc |
|---|---|---|---|---|
| L | bar | -0,003412 | [-0,006248, -0,000716] | **biz iyiyiz** |
| L | temas | -0,000103 | [-0,002423, +0,002228] | berabere |
| L | yaris | +0,004747 | [+0,001833, +0,008273] | **biz kotuyuz** |
| J | bar | -0,003052 | [-0,006164, +0,000056] | berabere |
| J | temas | -0,001367 | [-0,003508, +0,000763] | berabere |
| J | yaris | +0,003053 | [+0,000920, +0,005767] | **biz kotuyuz** |

### 7.3 Yaris fazi tek gercek acik

Bar ve temas fazlarinda gnubg'nin 0-ply'i ile ayni veya daha iyiyiz.
**Yaris fazinda iki modelde de anlamli olcude kotuyuz** (L +0,004747,
J +0,003053). gnubg0 yarista 0,000967 ER yapiyor -- neredeyse hatasiz,
cunku yaris neredeyse cozulebilir.

Bu, F8-37'nin en somut ve en degerli bulgusu: **siradaki is yaris fazi.**
Yaris 150 vaka (n=1000'in %15'i) ama kaybin neredeyse tamami orada.

gnubg'nin `eval` komutu en fazla 2-ply uretir (F6-32); 3-ply icin
`hint` protokolu gerekir.
