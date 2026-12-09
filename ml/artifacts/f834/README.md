# F8-34 -- Deger kafasina listwise siralama terimi

F8-33 (Kol H/I) **kapasiteyi** (2,81x parametre) ve **agirligi**
(`vw = 2,0`) reddetti: ikisi de deger kafasini anlamli iyilestirmiyor.
Teshis: deger kafasinin fazla hatasi **kuyrukta** -- ilk %1'lik vakalar
toplam kaybin %39,9'unu uretiyor (politikada %24,9); 26 vaka >0,1
(politikada 11), 4 vaka >0,5 (politikada 0).

Kok neden: deger kafasi `MSE(equity_of_probs, cand_equity)` ile
egitiliyor, MSE **olcege duyarli**. Equity 2,0 -> 1,9 hatasi ile
0,05 -> -0,05 hatasi ayni kaybi verir, ama hamle secimi ikincisinde
belirlenir. Politika kafasi **listwise** CE kullandigi icin olcek
degismez ve 2x daha iyi.

F8-34 deger kafasina ayni avantaji verir:

```
KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))
```

MSE kalibrasyon icin kalir (kup kararlari ve arama yapraklari mutlak
equity ister); listwise terim siralamayi dogrudan optimize eder.

| kol | mimari | deger hedefi | vw | listwise w | T |
|---|---|---|---|---|---|
| J | `large` 512-512-512 | `cand` | 1,0 | 0,5 | 0,05 |
| K | `large` 512-512-512 | `cand` | 1,0 | 1,0 | 0,05 |

Her iki kol: 40000 adim, batch 32, seed 0, duz simetri,
`--output-version 2`. Olcum: `value_diag --split all
--cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case`,
n=1000, gnubg 2-ply.

## Sonuc (n=1000)

| model | listwise w | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|
| D | 0,0 | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| **J** | **0,5** | **0,005787** | **0,007331** | **0,005834** | 0,005188 | 0,006520 | 0,004167 |
| K | 1,0 | 0,005970 | 0,007103 | 0,005928 | 0,004992 | 0,006843 | 0,003827 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

## Esli karsilastirma (bootstrap, 4000 ornek, n=1000)

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| J vs D (deger) | -0,006079 | [-0,009947, -0,003044] | J daha iyi |
| J vs C32 (deger) | -0,009183 | [-0,014309, -0,004845] | J daha iyi |
| J vs HV32 (deger) | -0,007010 | [-0,010089, -0,003764] | J daha iyi |
| J vs D (politika) | -0,000881 | [-0,002053, +0,000147] | berabere |
| J vs D (blend) | -0,000904 | [-0,002023, +0,000038] | berabere |
| J vs HV32 (blend) | -0,000287 | [-0,001538, +0,000879] | berabere |
| K vs D (deger) | -0,006307 | [-0,010761, -0,002758] | K daha iyi |
| K vs HV32 (deger) | -0,007238 | [-0,009943, -0,004590] | K daha iyi |
| K vs D (politika) | -0,000698 | [-0,001944, +0,000414] | berabere |
| K vs D (blend) | -0,000810 | [-0,002042, +0,000303] | berabere |
| J vs K (deger) | -0,000228 | [-0,002855, +0,001587] | berabere |
| J vs K (blend) | +0,000094 | [-0,000752, +0,000928] | berabere |

**Deger kafasi artik sampiyondan anlamli daha iyi.** J, HV32'nin
deger kafasini -0,007010 ile geciyor. Ve en onemlisi: **acik
kapandi**.

| model | deger vs politika | %95 GA | hukum |
|---|---|---|---|
| D | +0,006742 | [+0,003217, +0,011071] | politika daha iyi |
| **J** | **+0,001544** | [-0,000263, +0,004059] | **berabere** |
| K | +0,001133 | [-0,000056, +0,002609] | **berabere** |

F8-26'dan beri suren "deger kafasi darbogaz" teshisi **kapandi**.
Deger kafasi artik politika kafasindan istatistiksel olarak ayirt
edilemiyor.

## Kuyruk da kapandi

| model | deger top1% pay | >0,1 | >0,5 |
|---|---|---|---|
| D | %39,9 | 26 | 4 |
| **J** | **%34,4** | **11** | **1** |
| K | %27,4 | 13 | 0 |

`>0,1` vaka sayisi 26 -> 11 (politika kafasiyla ayni: 11). `>0,5`
vaka 4 -> 1. Yani listwise terim yalnizca ortalamayi degil **kuyrugu
da** duzeltiyor -- F8-33'un "kuyruk veri kaynakli olabilir" hipotezi
**reddedildi**.

## Doz: 0,5 ve 1,0 esdeger

J vs K her metrikte berabere. J politika kafasinda ve blend'de biraz
daha iyi (0,005787 / 0,005834 vs 0,005970 / 0,005928), K deger
kafasinda (0,007103 vs 0,007331) ve kuyrukta (>0,5 vaka 0 vs 1).
**Doz 0,5 secildi** -- politika kafasini koruyor ve blend daha iyi.

## Karisim hala bedava, ama kazanci iyice kuculdu

J'nin karisim taramasi: bar min w=0,0 (0,004952), contact min w=0,7
(0,006292), yaris min w=0,5 (0,002693). K'de bar min w=0,0 (0,004200),
contact min w=1,0 (0,006810), yaris min w=0,7 (0,003553).

Yani **w = 0,9 evrensel degil** -- hatta deger kafasi duzeldikce
karisim bar'da **w = 0**'i (saf deger) tercih ediyor. Karisimin
kurtardigi miktar D'de 0,004133 -> J'de 0,004167 (yaris, degismedi)
ama bar'da 0,005500 -> 0,005188. Karisim hala bedava; sadece artik
daha az sey kurtariyor.

## Karar

1. **Listwise deger terimi gonderilir** (`--value-listwise-weight
   0,5`, `--value-listwise-temperature 0,05`). Deger kafasi
   sampiyondan anlamli daha iyi **ve** politika kafasiyla berabere.
2. **Doz 0,5.** 1,0 esdeger; 0,5 politika kafasini koruyor.
3. **F8-26'dan beri suren "deger kafasi darbogaz" teshisi kapandi.**
   Deger kafasi artik secim kalitesinde politika kafasindan ayirt
   edilemiyor.
4. **Sirada F8-35:** (a) Kol B aramasinin yeniden olcumu -- arama
   tam olarak deger kafasini kullanir ve F8-27'de 1-ply arama
   sampiyona **zarar** veriyordu (-0,208 -> -0,223 ppg); deger kafasi
   artik anlamli daha iyi oldugu icin bu degisebilir. (b) Yaris hala
   en zayif faz (J'de deger 0,013407, politika 0,004020) -- yaris
   fazina ozel etiketleme. (c) `SearchSettings.Strength`'in uretim
   yoluna baglanmasi.
5. **Siralama karisimi C#'a tasindi** (F8-33): `SearchSettings.
   RankBlendWeight` + `SearchSettings.Strength`.

## Dosyalar

- `value_diag_J.json` -- Kol J, n=1000, `--per-case` (62.597 B)
- `value_diag_K.json` -- Kol K, n=1000, `--per-case` (62.637 B)

Karsilastirma betigi: `ml/runs/f833/compare.py` (gitignore'lu).

Ayrinti: `PHASES.md` §88, `ARCHITECTURE.md` §93, `ASSUMPTIONS.md` F8-34.1.