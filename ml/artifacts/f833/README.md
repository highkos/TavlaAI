# F8-33 -- Kapasite mi agirlik mi?

F8-32 Kol G, `cand` + `higgins-value` catismasinin kalan kisminin
**kapasite** oldugunu one surdu. F8-33 bunu iki kolla ayirir.

| kol | mimari | parametre | deger hedefi | vw | dw | simetri |
|---|---|---|---|---|---|---|
| H | `xlarge` 1024-1024-512 | 1.805.319 | `cand` | 1,0 | 0,0 | duz |
| I | `large` 512-512-512 | 642.567 | `cand` | 2,0 | 0,0 | duz |

Her iki kol: 40000 adim, batch 32, seed 0, `--output-version 2`,
`--profile` egitimle ayni. Olcum: `value_diag --split all
--cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case`,
n=1000, gnubg 2-ply.

## Sonuc (n=1000)

| model | mimari | vw | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|---|
| D | large | 1,0 | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| **H** | **xlarge** | 1,0 | 0,006835 | **0,012392** | 0,006787 | 0,005352 | 0,008063 | 0,004073 |
| I | large | 2,0 | 0,006727 | 0,013669 | 0,006767 | 0,005656 | 0,007982 | 0,003760 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

## Esli karsilastirma (bootstrap, 4000 ornek, n=1000)

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| H vs D (deger) | -0,001018 | [-0,004180, +0,002045] | berabere |
| H vs D (politika) | +0,000167 | [-0,000788, +0,001151] | berabere |
| H vs D (blend) | +0,000049 | [-0,000870, +0,000965] | berabere |
| I vs D (deger) | +0,000259 | [-0,003085, +0,003638] | berabere |
| I vs D (politika) | +0,000059 | [-0,000732, +0,000867] | berabere |
| I vs D (blend) | +0,000029 | [-0,000734, +0,000790] | berabere |

**Kapasite reddedildi.** 2,81x parametre deger kafasini yalnizca
-0,001018 iyilestiriyor ve bu anlamli degil. `valTop1` uc kolda da
ayni (D 0,8350 / H 0,8347 / I 0,8346) -- iki kafa da doygun.

**Agirlik reddedildi.** `vw = 2,0` hicbir sey yapmiyor (+0,000259).

## Teshis: hata kuyrukta

D'nin n=1000 kayip dagilimi:

| secici | ortalama | ilk %1 pay | ilk %5 pay | >0,1 vaka | >0,5 vaka | tam |
|---|---|---|---|---|---|---|
| `policy` | 0,006668 | %24,9 | %60,5 | 11 (%1,1) | 0 | 0,717 |
| `value` | 0,013410 | %39,9 | %68,4 | 26 (%2,6) | 4 (%0,4) | 0,692 |
| `blend` | 0,006738 | %24,6 | %60,3 | 12 (%1,2) | 0 | 0,716 |

Deger kafasinin fazla hatasi neredeyse tamamen bir avuc feci hatadan
geliyor. Ortalama dogruluk yakin; **siralama kuyrukta bozuluyor**.

## Kok neden: MSE olcege duyarli

Deger kafasi `MSE(equity_of_probs(probs), cand_equity)` ile
egitiliyor. Equity 2,0 ile 1,9 arasindaki 0,1'lik hata ile 0,05 ile
-0,05 arasindaki 0,1'lik hata **ayni** kaybi verir -- ama hamle
secimi ikincisinde belirlenir. Politika kafasi **listwise**
capraz-entropi kullanir; `softmax` adaylar arasinda oldugu icin
olcek **degismez**. Iki kafa arasindaki 2x fark buyuk olcude **kayip
fonksiyonu** farki.

## Siralama karisimi hala bedava

| faz | 1,0 | 0,9 | 0,8 | 0,7 | 0,5 | 0,0 |
|---|---|---|---|---|---|---|
| H bar | 0,005352 | 0,005352 | 0,005352 | **0,005316** | 0,006716 | 0,005768 |
| H contact | 0,008388 | 0,008063 | **0,007915** | 0,008352 | 0,008088 | 0,008662 |
| H race | **0,003093** | 0,004073 | 0,004420 | 0,004693 | 0,012933 | 0,038353 |
| I bar | **0,005160** | 0,005656 | 0,005276 | 0,005548 | 0,005980 | 0,006056 |
| I contact | 0,007933 | 0,007982 | **0,007825** | 0,007960 | 0,008177 | 0,009087 |
| I race | 0,004513 | 0,003760 | **0,003680** | 0,005207 | 0,032653 | 0,044687 |

Yarista deger kafasi tek basina 0,038353 (H) / 0,044687 (I) --
neredeyse kullanilamaz; karisim **12x** kurtariyor. `w = 0,9` yine
evrensel degil: HV32'deki sonuc **HV32'ye ozgu**.

## Karar

1. **Kapasite ve agirlik reddedildi.** Sorun kayip fonksiyonu.
2. **F8-34:** deger kafasina **listwise siralama terimi** --
   `KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))`. MSE
   kalibrasyon icin kalir (kup kararlari ve arama yapraklari mutlak
   equity ister), listwise terim siralamayi dogrudan optimize eder.
3. **Siralama karisimi C#'a tasindi:** `SearchSettings.
   RankBlendWeight` (0 = kapali) ve `SearchSettings.Strength`
   (`Default` + 0,9). `w = 0` eski davranisla bit-bit ayni.

## Dosyalar

- `value_diag_H.json` -- Kol H, n=1000, `--per-case` (62.786 B)
- `value_diag_I.json` -- Kol I, n=1000, `--per-case` (62.733 B)

Karsilastirma betigi: `ml/runs/f833/compare.py` (gitignore'lu).

Ayrinti: `PHASES.md` §87, `ARCHITECTURE.md` §92, `ASSUMPTIONS.md` F8-33.1.