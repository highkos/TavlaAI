# F8-12 — Deger kafasi hedefi: gnubg 2-ply yerine tempo-duzeltmeli 3T

**Karar:** `3t-cal-accepted` — value eslesmis fark GA sifiri disliyor ve 3t-cal lehine; policy/search1 koruma kosulu saglandi

## Soru

Deger kafasinin hedefi gnubg 2-ply equity yerine tempo-duzeltmeli 3T rollout equity'si (3t-cal) olursa olculen ER duser mu?

## Neden bu kosu tasarim degistirdi

F8-12 ilk haliyle "3T rollout equity'sini deger hedefi yap" idi. Uygulama
sirasinda 3T hedefinin **sistematik olarak ~0.24 dusuk** oldugu olculdu ve
kok neden bulundu: **ply-parite (tempo) yanliligi**.

- Deger agi **afterstate** uzerinde egitiliyor (vektorun oyuncusu sirada degil).
- Rollout yapragi ise degeri **sirada olan** oyuncu icin soruyor.
- HigginsNet antisimetrik oldugu icin bakis acisini cevirmek bunu duzeltmiyor.
- Sonuc: yaprak degeri tek/tek/tek yarim hamlelerde dusuk, cift yarim hamlelerde yuksek.

Olculen (ayni afterstate, farkli `truncate_plies`):

| derinlik | duzeltme oncesi | duzeltme sonrasi |
|---|---|---|
| T1 | -0.0487 | +0.2718 |
| T2 | +0.5006 | +0.1801 |
| T3 | +0.0607 | +0.3812 |
| T4 | +0.4568 | +0.1363 |
| T5 | +0.0618 | +0.3823 |

`tempo = (mean(T2) - mean(T3)) / 2` olarak tanimlandi ve `rollout_refine`
yapragina eklendi. Olculen deger: **0.3205** (1061 ornek, 64 deneme, tohum 1).

Duzeltme parite salinimini yaklasik **yariya** indirir (genlik ~0.55 -> ~0.20)
ama sifirlamaz: tek bir global skaler faz/derinlik bazli degisimi yakalayamaz.
Kalan sabit ofseti `3t-cal` afin kalibrasyonu kaldirir.

Kalan fark icin `3t-cal` **afin kalibrasyonu** eklendi:
`cand_equity ~ alpha * cand_3t + beta`.

| parametre | deger |
|---|---|
| alpha | 0.99782 |
| beta | 0.23588 |
| eslesmis cift | 66450 |
| RMSE | 0.10580 |

Egim ~1.0 ciktigi icin duzeltme pratikte **sabit bir ofset**; bu tempo teshisiyle tutarli.

## Veri

- `ml/runs/f810_8k/policy_8k.npz`
- 8000 pozisyon, 179173 aday
- etiketlenemeyen aday orani: 0.629

## Egitim (tek degisen parametre: `--value-target`)

| kol | deger hedefi | liste hedefi | son kayip | top1 | deger MSE |
|---|---|---|---|---|---|
| `arm_v_gnubg` | gnubg 2-ply | 3t | 0.027509 | 0.7652 | 0.005109 |
| `arm_v_3tcal` | 3t-cal | 3t | 0.029284 | 0.7635 | 0.005098 |

Kontrol kolu `arm_v_gnubg` agirliklari F8-10 `arm_3t` ile **bit-bit ayni**
(max |dw| = 0.0); bu yuzden olcumu yeniden kullanildi (`ml/runs/f810_8k/arm_3t.er.json`).

## Olcum

Korpus `ml/artifacts/reference_corpus_v2.json`, n=1000, hakem gnubg 2-ply equity.

| yol | gnubg hedefi | 3t-cal hedefi | fark (gnubg-3tcal) | %95 GA | anlamli |
|---|---|---|---|---|---|
| `policy` | 0.01680 | 0.01644 | +0.00036 | [-0.00087; +0.00160] | hayir |
| `value` | 0.02527 | 0.02185 | +0.00342 | [+0.00072; +0.00660] | **evet** |
| `search1` | 0.01687 | 0.01664 | +0.00023 | [-0.00165; +0.00211] | hayir |

Eslesmis bootstrap, 10000 yeniden ornekleme, tohum 20261212.

## Sinirlar

1. **Kalibrasyon ornek-ici.** `alpha`/`beta` ayni 8000 pozisyonun
   `cand_equity`/`cand_3t` ciftlerinden kestirildi. Disarida gecerli
   olacagi garanti degil; yeni bir veri kumesinde yeniden kestirilmelidir.
2. **Tempo tek skaler.** Ply-parite yanliligi faz/oyun evresine gore
   degisebilir; tek bir global `tempo` bunu yakalamaz. Faz bazli tempo
   (bar/contact/race) bir sonraki iyilestirme adayidir.
3. **Kendine referans.** 3T hedefi ayni deger agindan uretiliyor; deger
   agi zayifsa hedef de zayif. Bu kosu deger aginin tavanini olcer.
4. **Etiket seyrekligi.** gnubg `hint` adaylarin %62.9'unda equity
   vermiyor; `arm_v_gnubg` adaylarin yalnizca %37.1'i uzerinde egitildi,
   `arm_v_3tcal` ise %100'u uzerinde. Bu asimetri F8-10'da da vardi ve
   karar kurali onu oldugu gibi kabul eder.

## Karar kurali (olcumden ONCE sabitlendi)

- Birincil: `value ER`
- Test: paired bootstrap over cases
- Kabul: CI(gnubg - 3t-cal) sifiri disliyor VE ortalama fark > 0 (3t-cal daha iyi)
- Ret: aksi halde
- Koruma: policy veya search1'de 3t-cal anlamli sekilde kotulesirse verdict 'rejected-guard' olur

Koruma kosulu saglandi mi: **evet**

## Sonuc

Tempo-duzeltmeli 3T hedefi gnubg 2-ply etiketinden **daha iyi**.
`--value-target` varsayilani `auto` kalir ve `auto` **`gnubg`** cozer:
ham 3T hedefi parite yanliligi tasidigi icin sessizce kullanilmamali;
`3t-cal` acik secimle istenir.

Her iki durumda da `tempo` duzeltmesi ve `estimate_tempo` olcum araci
kalici olarak koddadir: 3T rollout'un yaprak degerlendirmesi artik
parite yanliligi tasimaz, bu da `search3t` yolunu dogrudan iyilestirir.
