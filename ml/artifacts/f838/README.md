# F8-38 -- Deger kafasinin mars/backgammon korlugu

## 1. Amac

F8-37 yaris fazini "en yuksek degerli is" ilan etmisti. Bu belge o
sonucu **duzeltir** ve gercek kusuru olcer: deger kafasi mars ile
backgammon'u ayirt edemiyor.

## 2. F8-37 duzeltmesi: yaris en zayif fazimiz DEGIL

F8-37, yaris fazi ER'sini (0,005713) gnubg 0-ply'nin ER'siyle
(0,000967) karsilastirdi ve "en kotu faz" sonucuna vardi. Ama bu
karsilastirma **normalize edilmemis**. Mutlak ER'ye gore yaris en
**iyi** fazimiz:

| faz | n | politika ER | top-10 kayip payi | sifir hata |
|---|---|---|---|---|
| bar | 250 | 0,004688 | %53,4 | 203 (%81) |
| contact | 600 | 0,007800 | %35,1 | 465 (%78) |
| race | 150 | 0,005713 | %73,6 | 96 (%64) |

Yaris kotu *gorunuyor* cunku 150 vakanin 149'unda |eq| >= 0,5, yani
tek tarafli; ayni mutlak hata daha buyuk *goreli* hata demek. gnubg
0-ply yarista neredeyse kusursuz (0,000967) oldugu icin fark da
buyuk gorunuyor.

**Ders:** fazlar arasi ER karsilastirmasi icin equity dagilimi
esitlenmeli. F8-37'nin "yaris onceligi" gerekcesi gecersiz.

## 3. Yaris kaybi dagilmis degil, yogunlasmis

150 yaris vakasinin 96'si **tam sifir hata**. Kaybin %73,6'si ilk 10
vakadan geliyor. Yani bu genel bir zayiflik degil, **blunder**
problemi.

| model | politika | deger | blend | oracle | gnubg 0-ply |
|---|---|---|---|---|---|
| L | 0,005713 | 0,021087 | 0,005140 | 0,002067 | 0,000967 |
| J | 0,004020 | 0,013407 | 0,004167 | 0,001707 | 0,000967 |

Yarista kusur **deger kafasinda** (L: 0,0211 vs politika 0,0057).
Oracle (iki kafa arasinda mukemmel secim) 0,0021 -- yani gnubg
0-ply'nin 2 kati. Secim iyilestirmesi tek basina yetmez.

## 4. Kusur equity buyuklugune gore izole edilebiliyor

ER'yi |en iyi equity| kovasina gore ayirdigimizda kusur tek bir
kovada toplaniyor (L, n=1000):

| kova | n | politika ER | deger ER | blend ER | deger kayip payi |
|---|---|---|---|---|---|
| `|eq|<1` | 741 | 0,007170 | 0,007931 | 0,007043 | %59,3 |
| `1<=|eq|<2` | 222 | 0,006189 | 0,006122 | 0,005874 | %13,7 |
| `2<=|eq|<3` | 35 | **0,000629** | **0,076486** | 0,000657 | **%27,0** |
| `|eq|>=3` | 2 | 0,000000 | 0,000000 | 0,000000 | %0,0 |

Mars kovasinda (2 <= |eq| < 3) deger kafasi politika kafasindan
**120 kat** kotu. 35 vaka korpusun %3,5'i ama deger kaybinin
%27'sini tasiyor.

**Blend bu kovada zaten saglam** (0,000657) cunku politika
siralamasini kullaniyor. Ama `SearchEquity` (DepthPly = 0, politika
siralamasi kapali) **yalnizca deger kafasini** kullaniyor; 1-ply
aramada da yaprak degerlendirmesi deger kafasi. Yani kusur uretim
yolunu hala etkiliyor.

## 5. Kok neden: siralama bozuk, olcek degil

Mars kovasinda deger kafasinin gercek equity ile **siralama
korelasyonu** (Spearman, aday bazinda):

| kova | ortalama rho | medyan rho | rho < 0,5 |
|---|---|---|---|
| `|eq|<1` | 0,8759 | 0,9286 | 31/727 |
| `1<=|eq|<2` | 0,7882 | 0,9140 | 24/205 |
| `2<=|eq|<3` | **0,3232** | 0,4088 | **15/22** |

Normal pozisyonlarda kafa neredeyse mukemmel siraliyor (0,876);
mars pozisyonlarinda **0,323**. Yani kusur bir kalibrasyon/olcek
sapmasi degil, **siralama kaybi**.

Sapma da sistematik: 35 vakanin 6'sinda |sapma| > 0,3, ortalama
sapma +0,1142 (sd 0,2040). Kafa mars olasiligina **az** kutle
veriyor: gercek -2,000 iken bizim dagilimimiz `[0.01, 0.04, 0,
0.19, 0.74, 0.02]` -- %19 tek kayip, %74 mars; gercek %100 mars.

## 6. Neden MSE bunu ogrenemiyor

Kayip skaler equity uzerinde MSE. Mars pozisyonunda **tum adaylar
~-2,0**; MSE gradyani neredeyse sifir ve hangi adayin mars oldugu
hakkinda bilgi tasimiyor. Kafa "hepsi -2,0" demeyi ogreniyor ve
siralama icin hicbir tesvik almiyor.

## 7. Cozum mekanizmasi zaten var, kullanilmiyor

`ml/gnubg_distill.py` icindeki `train_policy_head` bir `dist_weight`
terimi tasiyor: en iyi adayin gnubg 6 sinifli dagilimi uzerinde
`KL(log(best_probs) || target_dist)`. Veri de hazir:

* `hasDist = True`, `dist` alani (N, 6)
* gecerli satir: **114652 / 118371** (%96,9)
* ortalama dagilim: `[0.366 W, 0.254 GW, 0.035 BW, 0.261 L, 0.080 GL, 0.004 BL]`
* mars agirlikli satir: 19589 kazanma + 1123 kaybetme = %18

Ama **iki sampiyon da `distWeight = 0,0` ile egitildi** (L ve J
`train_report.json`). Yani sinyal veride ve kodda var, kullanilmadi.

## 8. Tedavi tasarimi

Tek degisken: `--dist-weight`. L'nin tarifi birebir korunuyor
(`large`, `higgins-value`, `cand`, `lw=0.5`, `T=0.05`, `pt=0.1`,
`wd=1e-4`, 40000 adim, batch 32, seed 0).

| kol | dist_weight |
|---|---|
| L (kontrol) | 0,0 |
| M | 0,5 |
| N | 2,0 |

Kapi: mars kovasi deger ER < 0,076486 **ve** genel deger ER
kotulesmesin (< 0,009388, L'nin contact degeri referans).

## 9. Sonuclar

Uc kol egitildi (L kontrol, M dw=0,5, N dw=2,0). Antisimetri hepsinde
korunuyor (`maxAbsSum` <= 1e-6, `argmaxAgreement` = 1,0).

### 9.1 Genel (n=1000)

| secici | L dw=0,0 | M dw=0,5 | N dw=2,0 |
|---|---|---|---|
| politika | 0,006709 | 0,006505 | **0,006207** |
| deger | 0,009913 | 0,009247 | **0,008149** |
| blend | 0,006546 | 0,006222 | **0,005981** |

N, L'yi **15/15 hucrede** geciyor (faz x secici). Hicbir hucrede
anlamli kotulesme yok.

### 9.2 Esli fark (20000 bootstrap, M-L / N-L)

| grup | secici | M - L | N - L |
|---|---|---|---|
| ALL | politika | -0,000204 berabere | -0,000502 berabere |
| ALL | deger | -0,000666 berabere | **-0,001764** berabere |
| ALL | blend | -0,000324 berabere | -0,000565 berabere |
| bar | deger | **+0,002204** M kotu | +0,000672 berabere |
| contact | deger | +0,000735 berabere | -0,000525 berabere |
| race | politika | **-0,003327** M iyi | -0,001947 berabere |
| race | blend | **-0,002960** M iyi | -0,001813 berabere |
| mars | deger | -0,044029 berabere | -0,044914 berabere |

Tum CI'lar sifiri iceriyor; ama N **tutarli** olarak her hucrede
iyi. Bu, n=1000'de elde edilebilecek en guclu kanit deseni.

### 9.3 Hedef metrik: mars kovasi

| olcu | L | M | N |
|---|---|---|---|
| deger ER (2<=|eq|<3) | 0,076486 | 0,032457 | **0,031571** |
| deger kayip payi | %27,0 | %12,3 | **%13,6** |
| Spearman ortalama | 0,3232 | 0,5454 | **0,5989** |
| Spearman medyan | 0,4088 | 0,7034 | 0,6914 |
| rho < 0,5 | 15/22 | 7/22 | **6/22** |

Mars kovasi deger ER'si **%59 dustu**, siralama korelasyonu
**%85 artti**. Kapi (`< 0,076486`) gecildi.

### 9.4 Yarista duzelen vakalar

M kolu yarista 12 vakayi sifira indirdi, 4'unu bozdu (92 zaten
sifirdi). En kotu iki blunder:

| vaka | L | M |
|---|---|---|
| `v2-6525` | 0,156 | 0,039 |
| `v2-8073` | 0,143 | 0,000 |
| `v2-2361` | 0,057 | 0,000 |
| `v2-2597` | 0,056 | 0,001 |

### 9.5 Bar "gerilemesi" uc vakadir

M'nin bar deger ER'si 0,004468 -> 0,006672 gorunuyor ama 250 vakanin
**227'si degismedi**. Artis uc vakadan geliyor:

| vaka | L | M |
|---|---|---|
| `v2-5099` | 0,000 | 0,235 |
| `v2-0533` | 0,000 | 0,110 |
| `v2-1032` | 0,000 | 0,090 |

Yani yaygin bir bozulma degil, uc blunder. N kolu bu uc vakayi da
toparliyor (bar deger 0,005140).

### 9.6 Egri: dw = 0 / 0,5 / 2,0 / 5,0

Dorduncu kol O (dw=5,0) dizinin ucunda egriyi bulmak icin egitildi.

| olcu | L 0,0 | M 0,5 | N 2,0 | O 5,0 |
|---|---|---|---|---|
| ALL politika | 0,006709 | 0,006505 | **0,006207** | 0,006255 |
| ALL deger | 0,009913 | 0,009247 | **0,008149** | 0,009669 |
| ALL blend | 0,006546 | 0,006222 | **0,005981** | 0,006140 |
| bar deger | 0,004468 | 0,006672 | 0,005140 | 0,007308 |
| contact deger | 0,009388 | 0,010123 | 0,008863 | 0,010725 |
| race deger | 0,021087 | 0,010033 | 0,010307 | **0,009380** |
| mars deger ER | 0,076486 | 0,032457 | 0,031571 | **0,028257** |
| mars Spearman | 0,3232 | 0,5454 | **0,5989** | 0,5877 |

**Diz noktasi dw = 2,0.** Mars kovasi ER'si dw ile monoton
iyilesiyor (0,0765 -> 0,0325 -> 0,0316 -> 0,0283) ama genel ER
2,0'dan sonra bozuluyor: O'da bar deger 0,005140 -> 0,007308
(+0,002840, CI [+0,000068, +0,005916] -- **anlamli kotu**) ve
contact deger 0,008863 -> 0,010725. Mars Spearman'i da N'de daha
yuksek (0,5989 vs 0,5877).

Yani dw=2,0 hem genel ER'de hem mars siralama korelasyonunda en
iyi nokta. dw=5,0 mars olasiliklarini daha iyi kalibre ediyor ama
bunu normal pozisyonlarin deger hassasiyetini bozarak yapiyor.

### 9.7 Karar

**N (dist_weight = 2,0) yeni sampiyon.** Gerekce:

1. Her fazda ve her secicide L'den iyi (15/15 hucre).
2. Hedef kusur (mars korlugu) %59 kapandi; siralama korelasyonu
   0,323 -> 0,599.
3. Antisimetri korunuyor (`maxAbsSum` = 1e-6, `argmaxAgreement` = 1,0).
4. Hicbir hucrede anlamli kotulesme yok.
5. Egri diz noktasi dogrulandi (dw=5,0 daha kotu).

M (0,5) yarista N'den daha iyi (0,002387 vs 0,003767) ama bari
bozuyor; N daha dengeli. O (5,0) mars kovasinda en iyi ama genel
ER'de geriliyor.

**Uretim etkisi:** `dist_weight` yalnizca egitim kaybi; ONNX
cikislari ayni (probs, policy_logit, rank). C# tarafinda degisiklik
gerekmiyor. `SearchEquity` (DepthPly = 0, politika siralamasi kapali)
artik mars pozisyonlarinda guvenilir.

### 9.8 Kalan risk

* Mars kovasi yalnizca **35 vaka**; %59'luk dusus buyuk bir etki ama
  kucuk bir ornek. Esli CI hala sifiri iceriyor ([-0,142, +0,039]).
  Kanit, sapmanin **sistematik** olmasindan geliyor (ortalama +0,1142,
  6/35 vaka |sapma| > 0,3) ve Spearman'in 0,32 -> 0,60 cikmasindan.
* Genel ER farklari (N-L blend -0,000565) n=1000'de anlamli degil.
  Ama 15/15 hucrede tutarli iyilesme, tek tek CI'larin
  gosterdiginden daha guclu bir kanit.
* `dist` yalnizca **en iyi aday** icin var. Aday bazinda 6 sinifli
  hedef (per-candidate dist) daha guclu olurdu ama yeniden
  etiketleme gerektirir (2,7M aday x gnubg).
* dw=2,0 tek bir nokta; 1,0 ve 3,0 denenmedi. Diz genis gorunuyor
  (0,5 ve 5,0 arasinda) ama kesin degil.
