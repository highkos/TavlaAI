# F8-32 -- Deger kafasi darbogazi: olcum kanitlari

Bu dizin F8-32'nin **dogrulayici** olcumlerini icerir. Ayrinti:
`PHASES.md` §86, `ARCHITECTURE.md` §91, `ASSUMPTIONS.md` F8-32.1.

## Dosyalar

| dosya | icerik |
|---|---|
| `value_diag_<kol>.json` | 1000 vaka uzerinde secici basina ER, GA, faz ortalamalari ve **vaka bazinda kayiplar** (`perCase`) |
| `champion_hv32.onnx` | en iyi toplam ER'li model (F8-28 `higgins-value`) |
| `champion_hv32.onnx.parity.json` | ONNX/Torch eslik raporu |

`perCase` alanlari esli bootstrap testini yeniden uretmek icin
gereklidir (`value_diag.paired_difference`).

## Olcum kosullari

- Korpus: `ml/artifacts/reference_corpus_v3.json`, `--split all`
  (1000 vaka: bar 250 / contact 600 / yaris 150)
- Referans: gnubg 2-ply, kalici surec (`persistent=True`)
- Referans onbellegi: `ml/runs/f832/ref_v3_all.json` (yeniden
  uretilebilir, ~13 dk)

## Sonuclar (n=1000)

| model | deger hedefi | simetri | politika | deger | blend | bar | contact | yaris |
|---|---|---|---|---|---|---|---|---|
| C32 | best-only | duz | 0,006472 | 0,016514 | 0,006460 | 0,005280 | 0,007667 | 0,003600 |
| HV32 | best-only | higgins-value | 0,006487 | 0,014341 | **0,006121** | 0,004404 | 0,007642 | 0,002900 |
| D | cand | duz | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| E | cand + KL | duz | 0,006674 | 0,015511 | 0,006440 | 0,004540 | 0,007787 | 0,004220 |
| F | cand | higgins-value | 0,006644 | 0,032594 | 0,006779 | 0,006192 | 0,007785 | 0,003733 |
| G | cand + KL | higgins-value | 0,006745 | 0,017697 | 0,006669 | 0,004260 | 0,008152 | 0,004753 |

G kolu F'nin **agirlik kontrolu**: ayni `cand` + `higgins-value`
cifti, fakat `vw = 0,5` / `dw = 0,5` (F'de 1,0 / 0,0).

## Esli karsilastirmalar (bootstrap, 4000 ornek)

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| **cand vs best-only (deger)** | **-0,003104** | **[-0,006947, -0,000172]** | **cand daha iyi** |
| cand vs best-only (politika) | +0,000196 | [-0,000708, +0,001111] | berabere |
| blend vs politika (HV32) | -0,000366 | [-0,000774, -0,000026] | blend daha iyi |
| blend vs politika (C32) | -0,000012 | [-0,000438, +0,000330] | berabere |
| blend vs politika (D) | +0,000070 | [-0,000224, +0,000393] | berabere |
| blend vs politika (E) | -0,000234 | [-0,000617, +0,000042] | berabere |
| F vs HV32 (deger) | +0,018253 | [+0,012887, +0,024324] | HV32 daha iyi |
| F vs D (deger) | +0,019184 | [+0,014022, +0,024450] | D daha iyi |
| F vs C32 (deger) | +0,016080 | [+0,009704, +0,022157] | C32 daha iyi |
| D vs HV32 (deger) | -0,000931 | [-0,005171, +0,003931] | berabere |
| HV32 vs D (blend) | -0,000617 | [-0,001538, +0,000332] | berabere |
| G vs F (deger) | -0,014897 | [-0,020319, -0,009907] | G daha iyi |
| G vs HV32 (deger) | +0,003356 | [+0,000540, +0,006505] | HV32 daha iyi |
| G vs D (deger) | +0,004287 | [-0,001028, +0,009407] | berabere |
| G vs C32 (deger) | +0,001183 | [-0,004851, +0,006704] | berabere |
| G vs D (politika) | +0,000077 | [-0,000978, +0,001153] | berabere |
| G vs D (blend) | -0,000069 | [-0,001213, +0,001105] | berabere |
| G vs HV32 (blend) | +0,000548 | [-0,000224, +0,001393] | berabere |
| G deger vs politika | +0,010952 | [+0,007708, +0,014531] | politika daha iyi |
| G blend vs politika | -0,000076 | [-0,000673, +0,000666] | berabere |

## Uc bulgu

1. **`cand` gercek.** Deger kafasini anlamli iyilestiriyor
   (-0,003104, GA sifiri disliyor) ve politika kafasina dokunmuyor.
2. **Blend kazanci n=350'de gurultuydu.** n=350'de E'nin blend'i
   (0,005791) en iyi gorunuyordu; n=1000'de C32 ile ayni. Yalnizca
   HV32'de anlamli.
3. **`cand` + `higgins-value` catisiyor.** F'nin deger kafasi
   0,032594 -- her seyden anlamli kotu. Antisimetri korunuyor, yani
   bozulma simetride degil kalitede.
4. **Catisma agirlikla acilmiyor.** G kolu ayni cifti `vw = 0,5` ile
   egitti: 0,032594 -> 0,017697 (F'ye gore -0,014897, anlamli). Yani
   kaybin bir kismi agirliklandirmayla geri alinabiliyor, ama deger
   kafasi hala HV32'den anlamli kotu (+0,003356) ve D ile berabere.
   **Kalan acik kalite degil kapasite.** F8-33'un sorusu bu.

## Yeniden uretme

```
python ml/value_diag.py --model ml/artifacts/f832/champion_hv32.onnx \
  --corpus ml/artifacts/reference_corpus_v3.json --split all \
  --cache ml/runs/f832/ref_v3_all.json --per-case --rank-blend \
  --out out.json --md out.md
```
## Siralama karisimi agirlik taramasi (HV32, n=1000)

| faz | w=1,0 | **w=0,9** | w=0,8 | w=0,7 | w=0,5 | w=0,0 |
|---|---|---|---|---|---|---|
| bar | 0,004740 | **0,004404** | 0,004968 | 0,005260 | 0,006356 | 0,008636 |
| contact | 0,008105 | **0,007642** | 0,008310 | 0,009280 | 0,012037 | 0,016547 |
| yaris | 0,002927 | **0,002900** | 0,004720 | 0,004680 | 0,010153 | 0,015027 |

`w = 0,9` uc fazda da minimum. n=350'de gorunen faz basina farklar
(bar 0,2-0,3 / contact 0,9 / yaris 0,7) gurultuydu. **Tek global
`w = 0,9` yeterli.**