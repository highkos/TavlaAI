# F8-36 -- 1-ply arama varyantlari: max yanliligi mi, hedef uyusmazligi mi?

**Tarih:** F8-35 sonrasi. **Durum:** tamamlandi, karar: hedef uyusmazligi.

## Soru

F8-35, 1-ply aramanin politika kafasini gecemedigini ve acigin deger
kafasi duzeldikce **buyudugunu** gosterdi:

| model | policy | value | search1 | search1 - policy |
|---|---|---|---|---|
| HV32 | 0.006487 | 0.014341 | 0.009779 | +0.003292 |
| J | 0.005787 | 0.007331 | 0.009542 | +0.003755 |
| L | 0.006709 | 0.009913 | 0.012224 | +0.005515 |

Iki rakip aciklama vardi:

- **A) Max yanliligi (winner's curse).** `max_o V_o(o)` ~20 gurultulu
  tahminin maksimumu; yukari yanli. Deger kafasi duzeldikce gurultu
  azalir ama max yanliligi kalir.
- **B) Hedef uyusmazligi.** Deger kafasi afterstate equity'si ile
  egitiliyor; 1-ply baska bir buyukluk hesaplar.

## Yontem

`search_variants.py` ayni 1-ply iskeletinde yanit secimini degistirir.
Hepsi `V1(a) = -E_zar[ ... ]`:

| varyant | yanit secimi |
|---|---|
| `search1` | `max_o V_o(o)` (mevcut, F8-35) |
| `search1p` | `V_o(argmax_o logit_o)` -- politika kafasi secer |
| `search1m` | `sum_o p_o V_o(o)` -- politika agirlikli beklenti |
| `search1avg` | `mean_o V_o(o)` -- duz ortalama (kontrol) |

Politika kafasi deger kafasindan daha iyi (L: 0.0067 vs 0.0099), yani
yanit secimini o yaparsa max yanliligi buyuk olcude kalkar. A dogruysa
`search1p` ve `search1m` `search1`'i **gecmeli**.

Olcum: n=1000, `--split all`, gnubg 2-ply referansi
(`ml/runs/f832/ref_v3_all.json`), esli bootstrap 4000.

## Sonuc -- L (sampiyon)

| yol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| policy | 0.006709 | [0.005366, 0.008206] | 0.723 | 0.004688 | 0.007800 | 0.005713 |
| value | 0.009913 | [0.007212, 0.013422] | 0.705 | 0.004468 | 0.009388 | 0.021087 |
| search1 | 0.012224 | [0.010113, 0.014605] | 0.681 | 0.010236 | 0.014003 | 0.008420 |
| search1p | 0.012000 | [0.009907, 0.014372] | 0.687 | 0.010172 | 0.013658 | 0.008413 |
| search1m | 0.014186 | [0.011907, 0.016713] | 0.665 | 0.011472 | 0.016758 | 0.008420 |
| search1avg | 0.032870 | [0.028253, 0.037797] | 0.581 | 0.027064 | 0.041402 | 0.008420 |

## Sonuc -- J (en iyi ham ER, duz simetri)

| yol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| policy | 0.005787 | [0.004710, 0.006969] | 0.728 | 0.005048 | 0.006537 | 0.004020 |
| value | 0.007331 | [0.005384, 0.010034] | 0.725 | 0.004952 | 0.006803 | 0.013407 |
| search1 | 0.009542 | [0.007746, 0.011464] | 0.704 | 0.007384 | 0.008683 | 0.016573 |
| search1p | 0.009542 | [0.007746, 0.011464] | 0.704 | 0.007384 | 0.008683 | 0.016573 |
| search1m | 0.011285 | [0.009402, 0.013282] | 0.680 | 0.008536 | 0.011122 | 0.016520 |
| search1avg | 0.053400 | [0.047347, 0.059755] | 0.467 | 0.043568 | 0.066955 | 0.015567 |

## Esli farklar (bootstrap 4000)

| karsilastirma | L | J |
|---|---|---|
| `search1p` vs `search1` | -0.000224 [-0.000635, +0.000164] berabere | +0.000000 [0, 0] **ayni** |
| `search1m` vs `search1` | +0.001962 [+0.000966, +0.003023] kotu | +0.001743 [+0.000927, +0.002587] kotu |
| `search1avg` vs `search1` | +0.020646 [+0.016334, +0.025290] kotu | +0.043858 [+0.037970, +0.050175] kotu |
| `search1p` vs `policy` | +0.005291 [+0.002927, +0.007776] kotu | +0.003755 [+0.001875, +0.005705] kotu |
| `search1m` vs `policy` | +0.007477 [+0.005017, +0.010226] kotu | +0.005498 [+0.003478, +0.007650] kotu |
| `search1` vs `value` | +0.002311 [-0.001507, +0.005808] berabere | +0.002211 [-0.000843, +0.004808] berabere |
| `search1p` vs `value` | +0.002087 [-0.002014, +0.005647] berabere | +0.002211 [-0.000771, +0.004856] berabere |
| `search1m` vs `value` | +0.004273 [+0.000160, +0.007913] kotu | +0.003954 [+0.000845, +0.006594] kotu |

## Karar

**A (max yanliligi) reddedildi. B (hedef uyusmazligi) dogrulandi.**

1. `search1p` `search1` ile **istatistiksel olarak ayni**; J'de **birebir
   ayni** (fark tam 0.000000). Yani politika kafasinin sectigi yanit,
   deger kafasinin maksimumunun sectigi yanitla ayni. Maksimum gurultulu
   bir aykiri deger secmiyor -- winner's curse yok.
2. `search1m` (politika agirlikli beklenti) `search1`'den **anlamli
   olcude kotu**. Maksimumu yumusatmak zarar veriyor.
3. `search1avg` (duz ortalama) **felaket** (+0.021 L, +0.044 J). Deger
   kafasi yanit dagilimi uzerinde kalibre degil.

Yani 1-ply arama kaybi bir **tahmin gurultusu** problemi degil, bir
**buyukluk uyusmazligi** problemi. `V(a)` afterstate equity'sini tahmin
ediyor; `V1(a) = -E[max_o V_o(o)]` baska bir buyukluk.

## Neden 0-ply zaten dogru tahminci

Deger kafasi `cand` hedefiyle egitiliyor: her adayin gnubg 2-ply
equity'si. Yani `V(a)` **dogrudan** `eq[a]`'yi tahmin ediyor -- ER'nin
olctugu buyuklugun ta kendisi. 0-ply argmax bu yuzden dogru tahminci.

1-ply arama `V1(a) = -E[max_o V_o(o)]` hesaplar: rakibin en iyi
yanitindan **sonraki** deger. Bu, `eq[a]` degil. Ustelik derinlik
olarak gnubg **1-ply**'a karsilik gelir, olcum ise gnubg **2-ply**
referansina karsi yapiliyor.

Politika kafasi ise gnubg 2-ply'nin **secimini** dogrudan taklit ediyor
(listwise/classification). Bu yuzden 0-ply politika, 1-ply aramayi
geciyor: hedefin taklidi, hedefin sig bir yeniden insasindan iyi.

## Cikarim

Arama kazanci icin deger kafasinin **arama bileseni** olarak egitilmesi
gerekir: etiket, afterstate'in kendi equity'si degil, arama
derinligindeki degeri olmali. gnubg'nin 0/1/2-ply icin ayri aglar
tutmasi tesaduf degil.

Bu, F8-35'in "--value-target pos" onerisini **duzeltir**: sorun
pozisyon/afterstate ekseni degil, **arama derinligi** ekseni.

## Dosyalar

- `search_variants.py` -- olcum betigi (kopya; asil calisma dosyasi
  `ml/runs/f836/` altinda, gitignore'lu).
- `variants_L.json`, `variants_J.json` -- ham sonuclar (yol basina
  ozet + `perCase` kayiplari + `paired`).
