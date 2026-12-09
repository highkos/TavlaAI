# F8-35 -- Antisimetri + listwise: Kol L ve arama yeniden olcumu

F8-34 (Kol J) deger kafasini duzeltip politika kafasiyla **berabere**
getirdi (deger 0,007331, politika 0,005787, blend 0,005834). Ama J
**duz simetri**: max abs(V(turn) + V(opp)) = 2,372, argmax uyumu 0,454.
Sampiyon HV32 ise kusursuz antisimetrik (max abs(V+V') = 0,000) ama
deger kafasi zayif (0,014341).

F8-32 Kol F `cand` + `higgins-value` **catismasini** gostermisti
(deger 0,032594). O zaman kok neden kapasite sanildi; F8-33 kapasiteyi
reddetti, F8-34 ise sorunun **kayip fonksiyonu** oldugunu gosterdi.
Yani catisma da kayip fonksiyonundan olabilir.

F8-35 iki is yapar:

1. **Kol L** -- antisimetri **ve** kapali deger acigini birlestirir.
2. **Kol B yeniden olcumu** -- deger kafasi artik iyi olduguna gore
   1-ply arama kazaniyor mu?

## Kol L

| kol | mimari | simetri | deger hedefi | vw | listwise w | T |
|---|---|---|---|---|---|---|
| L | `large` 512-512-512 | `higgins-value` | `cand` | 1,0 | 0,5 | 0,05 |

40000 adim, batch 32, seed 0, `--output-version 2 --profile large`.
Olcum: `value_diag --split all --cache ml/runs/f832/ref_v3_all.json
--rank-blend --per-case`, n=1000, gnubg 2-ply.

### Sonuc

| model | simetri | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|
| C32 | duz | 0,006472 | 0,016514 | 0,006460 | 0,005280 | 0,007667 | 0,003600 |
| HV32 | higgins-value | 0,006487 | 0,014341 | 0,006121 | 0,004404 | 0,007642 | 0,002900 |
| D | duz | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| J | duz | 0,005787 | 0,007331 | 0,005834 | 0,005188 | 0,006520 | 0,004167 |
| K | duz | 0,005970 | 0,007103 | 0,005928 | 0,004992 | 0,006843 | 0,003827 |
| **L** | **higgins-value** | **0,006709** | **0,009913** | **0,006546** | 0,004424 | 0,007782 | 0,005140 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

### Esli farklar (bootstrap, 4000 ornek, n=1000)

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| L vs HV32 (deger) | -0,004428 | [-0,007886, -0,000454] | L daha iyi |
| L vs C32 (deger) | -0,006601 | [-0,011284, -0,002807] | L daha iyi |
| L vs D (deger) | -0,003497 | [-0,006712, -0,000853] | L daha iyi |
| L vs J (deger) | +0,002582 | [+0,000601, +0,005257] | J daha iyi |
| L vs K (deger) | +0,002810 | [+0,000189, +0,006356] | K daha iyi |
| L vs HV32 (politika) | +0,000222 | [-0,000844, +0,001303] | berabere |
| L vs J (politika) | +0,000922 | [-0,000155, +0,002116] | berabere |
| L vs HV32 (blend) | +0,000425 | [-0,000686, +0,001540] | berabere |
| L vs J (blend) | +0,000712 | [-0,000360, +0,001919] | berabere |
| L vs C32 (blend) | +0,000086 | [-0,000934, +0,001158] | berabere |
| L vs D (blend) | -0,000192 | [-0,001206, +0,000840] | berabere |

**L, HV32'yi domine ediyor:** deger kafasi anlamli daha iyi, politika
ve blend berabere, antisimetri ayni (kusursuz). L **yeni sampiyon** --
ilk kez hem antisimetrik hem rekabetci deger kafasina sahip model.

J hala en iyi ham ER modeli (deger kafasinda +0,002582 onde) ama
antisimetri garantisi yok.

### Antisimetri

| model | max abs(V+V') | ort abs(V+V') | argmax uyumu |
|---|---|---|---|
| HV32 | 0,000000 | 0,000000 | 1,000 |
| **L** | **0,000000** | **0,000000** | **1,000** |
| J | 2,372413 | 0,615873 | 0,454 |
| K | 2,348318 | 0,610160 | 0,436 |

Listwise terim `higgins-value` mimarisinde antisimetriyi bozmuyor.
F8-32 Kol F'nin cokusu kayip fonksiyonundandi, mimariden degil.

### Deger vs politika acigi

| model | deger vs politika | %95 GA | hukum |
|---|---|---|---|
| C32 | +0,010042 | [+0,005604, +0,015479] | politika daha iyi |
| HV32 | +0,007854 | [+0,005662, +0,010345] | politika daha iyi |
| D | +0,006742 | [+0,003217, +0,011071] | politika daha iyi |
| **L** | **+0,003204** | [+0,000384, +0,006929] | **politika daha iyi** |
| J | +0,001544 | [-0,000263, +0,004059] | berabere |
| K | +0,001133 | [-0,000056, +0,002609] | berabere |

L acigi HV32'ye gore yaridan fazla kapatti ama tamamen kapatmadi:
antisimetri kisiti deger kafasina bir miktar ifade gucu kaybettiriyor.

## Kol B yeniden olcumu: arama hala zarar veriyor

F8-26 (Kol B) 1-ply aramanin politika kafasini gecemedigini gosterdi
(ppg -0,208 -> -0,223) ve nedeni **deger kafasinin** zayifligiydi.
F8-34 o nedeni ortadan kaldirdi. `search_er.py` ayni soruyu
`er_paths.search1_values` (saf ONNX + refgen, gnubg gerekmez) ve
onbellekli referansla yeniden sorar -- saniyeler degil, dakikalar.

| model | politika | deger | search1 | search1 vs politika | hukum |
|---|---|---|---|---|---|
| HV32 | 0,006487 | 0,014341 | 0,009779 | +0,003292 [+0,001173, +0,005639] | arama daha kotu |
| J | 0,005787 | 0,007331 | 0,009542 | +0,003755 [+0,001869, +0,005741] | arama daha kotu |
| L | 0,006709 | 0,009913 | 0,012224 | +0,005515 [+0,003278, +0,008153] | arama daha kotu |

| model | search1 vs deger | %95 GA | hukum |
|---|---|---|---|
| HV32 | -0,004562 | [-0,006654, -0,002463] | arama daha iyi |
| J | +0,002211 | [-0,001692, +0,005869] | berabere |
| L | +0,002311 | [-0,001692, +0,005869] | berabere |

Arama hala anlamli sekilde zarar veriyor ve acik deger kafasi
duzeldikce **buyuyor** (HV32 +0,0033 -> J +0,0038 -> L +0,0055).
Yani F8-26'nin sonucu deger kafasinin kalitesiyle aciklanmiyor.
Arama yalnizca **kotu** deger kafasina gore kazaniyor.

### Kok neden: hedef uyusmazligi

Deger kafasi `cand` hedefiyle, yani **afterstate equity** ile
egitiliyor; `V(a)` dogrudan `eq[a]`'yi tahmin eder ve ER olcumu tam
olarak bu buyuklugu olcer. 1-ply arama ise

```
V1(a) = -E[max_o V_o(o)]
```

hesaplar -- rakibin en iyi yanitindan **sonraki** deger, baska bir
buyukluk. Deger kafasi bu buyukluge kalibre degil; ustelik ~20 yanitin
**maksimumu** gurultulu tahminlerde yukari yanli (winner's curse).
0-ply argmax zaten dogru kestirici oldugu icin arama yalnizca yanli
ekler.

Arama ancak deger kafasi **pozisyon** (pre-roll) equity'si ile
egitilirse kazandirir: o zaman arama, pozisyon degerini afterstate
degerine cevirmek icin **gerekli** olur. gnubg'nin 1-ply/2-ply
netlerini ayri egitmesinin nedeni budur.

## Mimari hukum

1. **Kol L yeni sampiyon** (antisimetri + rekabetci deger kafasi).
2. **Listwise terim `higgins-value` ile uyumlu**; F8-32 Kol F'nin
   cokusu kayip fonksiyonundandi.
3. **J en iyi ham ER modeli** ama antisimetri garantisi yok; uretim
   icin L tercih edilir.
4. **1-ply arama gonderilmez.** `SearchSettings.Strength` (depth 1)
   ayni hedef uyusmazligini tasir. Arama kazanci icin pozisyon
   equity'si ile egitilmis ayri bir deger kafasi gerekir.
5. **Sirada:** pozisyon-equity deger hedefi (`--value-target pos`),
   yaris fazina ozel etiketleme, `lw`/`T` taramasi.

## Dosyalar

- `value_diag_L.json` -- Kol L, n=1000, `--per-case` (61.965 B)
- `search_er_J.json` -- Kol J, politika/deger/search1, n=1000 (30.838 B)
- `search_er_L.json` -- Kol L, ayni (30.923 B)
- `search_er_HV32.json` -- HV32, ayni (31.000 B)

Betikler (gitignore'lu): `ml/runs/f835/run_sweep.ps1`,
`ml/runs/f835/search_er.py`.

Ayrinti: `PHASES.md` §89, `ARCHITECTURE.md` §94,
`ASSUMPTIONS.md` F8-35.1.
