# F8-40 -- DAgger: kendi dagitimimizdan gelen pozisyonlarla yeniden egitim

F8-39, degerlendirme korpusunun modelimizin kendi oyunundan **hic**
pozisyon icermedigini gosterdi (`sourceCounts.self = 0`) ve iki dagitim
0,9904 AUC ile ayrilabiliyor. Ayni pozisyonlarda gnubg 0-ply 0,002452,
bizim model 0,011848 -- yani pozisyonlar zor degil, biz dagitim disiyiz.
F8-40 standart cozumu uygular: DAgger (Ross, Gordon ve Bagnell, 2011).

Tek degisken **veri kumesi**. Mimari, kayip, tarif, tohum: hepsi N ile
ayni.

## 1. Yontem

1. **Toplama.** N - N, 1200 oyun, tohum 20261211, 0-ply politika-argmax
   (`corpus2._play_game` + `corpus2._model_chooser`). 60.009 karar
   kaydi, `board_hash` ile tekillestirilmis 56.405 pozisyon. 1000
   referans-korpus hash'i dislandi (sizinti filtresi). Faz etiketi
   `er_harness.classify_phase` ile. Kullanilabilir: contact 22.851,
   bar 17.768, race 4.293.
2. **Faz dengeleme.** Korpusun faz paylari korunur (contact %60 /
   bar %25 / race %15) ki tek degisken *hangi* pozisyonlar olsun, faz
   karisimi degil. Yazilan: 12.000 / 5.000 / 3.000 = **20.000**.
3. **Etiketleme.** gnubg 2-ply, aday-bazli equity + 6 sinifli `dist`,
   mevcut korpusun etiketlemesiyle ayni. 8 paralel dilim, 298 dakika
   duvar saati. 19.999 etiketlendi (1 atlandi), 458.469 aday, aday
   ortalamasi 22,9.
4. **Birlestirme.** 118.371 (mevcut korpus) + 19.999 = **138.370**
   pozisyon, 3.185.741 aday. Self-play payi %14,5.
5. **Egitim.** N'nin tarifi birebir: `large`, `higgins-value`,
   `--value-target cand`, `--value-listwise-weight 0.5`,
   `--dist-weight 2.0`, 40.000 adim, batch 32, cosine, tohum 0.
   642.567 parametre. En iyi adim 38.000, 34 dakika.
6. **Ihracat.** ONNX v2, `--profile large`. Parite: max |dval| 1,371e-06,
   max |dpol| 3,815e-05.
7. **Olcum.** Iki korpusta: gnubg korpusu (n = 1000, kapi 1) ve taze
   self-play seti (n = 1000, kapi 2, tohum 20261212 -- egitimde
   kullanilmayan). Ayrica ayni sette gnubg 0-ply kontrolu.

## 2. Kapilar

| kapi | esik | olculen | sonuc |
|------|-------|---------|-------|
| 1. gnubg korpusu policy ER | <= 0,0065 | **0,006494** | gecti |
| 2. taze self-play contact ER | < 0,010 | **0,007595** | gecti |

Kapi 1 kil payi geciyor: 0,006494 esige 6e-06 mesafede. Esik
keyfiydi (N'nin 0,006207'sinin %5 ustu); bu yuzden esige degil
**esdegerlige** bakmak gerekir: eslesmis fark +0,000287
[-0,000906, +0,001446] = berabere.

## 3. Sonuclar

### 3.1 gnubg korpusu (n = 1000, gnubg 2-ply referans)

| secici | N | P (DAgger) | eslesmis P - N |
|--------|---|-----------|----------------|
| `policy` | 0,006207 | 0,006494 | +0,000287 [-0,000906, +0,001446] berabere |
| `value` | 0,008149 | **0,007072** | -0,001077 [-0,003108, +0,000526] berabere |
| `blend` | 0,005981 | 0,006202 | -- |
| tam isabet (policy) | 0,737 | 0,721 | -- |

Faz bazinda (policy, eslesmis):

| faz | N | P | P - N | %95 GA |
|-----|---|---|-------|--------|
| bar | 0,005288 | 0,006852 | +0,001564 | [-0,000136, +0,003352] |
| contact | 0,007200 | 0,007215 | +0,000015 | [-0,001728, +0,001612] |
| race | 0,003767 | 0,003013 | -0,000753 | [-0,003607, +0,002560] |

Hicbir fazda anlamli gerileme yok. Bar en buyuk gorsel gerileme
(+%30) ama GA sifiri iceriyor ve n = 250.

**Deger kafasi korpusta iyilesti**: 0,008149 -> 0,007072 (-%13).
Bu beklenen bir sonuc: DAgger pozisyonlari deger hedefi icin de yeni
bilgi tasiyor.

### 3.2 Taze self-play seti (n = 1000, tohum 20261212)

| faz | N | P | P - N | %95 GA |
|-----|---|---|-------|--------|
| **tumu** | 0,009910 | **0,006702** | **-0,003208** | **[-0,005030, -0,001436]** |
| bar | 0,006036 | 0,006448 | +0,000412 | [-0,001616, +0,002584] |
| **contact** | 0,012388 | **0,007595** | **-0,004793** | **[-0,007552, -0,002193]** |
| race | 0,006453 | 0,003553 | -0,002900 | [-0,007287, +0,000633] |

Tam isabet: 0,641 -> 0,692.

Hedeflenen faz (contact) **-%38** ve anlamli. Bar hafif geriledi ama
berabere. Race iyilesme yonunde ama n = 150.

### 3.3 gnubg 0-ply kontrolu (ayni taze set, n = 1000)

| yol | ER | bar | contact | race |
|-----|----|-----|---------|------|
| gnubg 0-ply | 0,003736 | 0,004016 | 0,004478 | 0,000300 |
| gnubg 2-ply (referans) | 0,000000 | 0,000000 | 0,000000 | 0,000000 |
| N | 0,009825 | 0,007128 | 0,012178 | 0,004907 |
| P (DAgger) | 0,006810 | 0,005132 | 0,008413 | 0,003193 |

Eslesmis farklar (gnubg 0-ply'ye karsi):

- N: +0,006089 [+0,004325, +0,007965] -- gnubg 0-ply daha iyi
- P: +0,003074 [+0,001722, +0,004592] -- gnubg 0-ply hala daha iyi

Oran: **N 2,63x, P 1,82x**. F8-39'un set A'sinda N 4,83x idi; bu taze
set N icin daha kolay (2,63x). Ayni set uzerinde DAgger boslugu
2,63x'ten 1,82x'e indirdi -- **kapatmadi**.

## 4. Yorum

**DAgger calisiyor.** Iki kapi da gecti, contact ER'si %38 dustu,
korpus esdeger kaldi, deger kafasi korpusta iyilesti. Tek tur icin
beklenen buyuklukte bir kazanc.

**Ama bosluk kapanmadi.** Kendi pozisyonlarimizda hala gnubg 0-ply'nin
1,82 katiyiz. Iki aciklama var ve ikisi de test edilebilir:

1. **Tek tur yetersiz.** Standart uygulama 2-3 turdur: her tur durum
   dagitimini kaydirir, cunku model degisince ziyaret ettigi
   pozisyonlar da degisir. Bizim 20k pozisyon *eski* N'nin dagitimindan
   geldi; P yeni pozisyonlara gidiyor.
2. **Pay cok kucuk.** Self-play pozisyonlari karisimin %14,5'i. Egitim
   adim basina bunlarin yalnizca ~1/7'sini goruyor. %30-40 pay daha
   guclu bir sinyal olabilir.

**Faz dengesi bir kisit.** Korpusun %60/%25/%15'i korundu. Ama
self-play setinin gercek dagilimi farkli: 2495 vakada contact 1186,
bar 782, **bearoff 344**, race 177, closed 6. Yani modelin oyununun
%14'u bearoff -- korpusta hic yok, olcumde de yok. Bu bilincli:
kapi 2'yi korpusla karsilastirilabilir tutmak icin. Ama gercek oyun
ici hata orani bearoff'u da icerir.

**Neden kayma var: oyun derinligi.** F8-39'un ayirt edici
ozelliklerinin cozumu (bkz. `feature_decode.json` ve PHASES.md 93.10)
yapisal farklar veriyor -- model 5-nokta ve 6-noktayi yapar, gnubg
2-ply ace-noktasini yigar ve anchor tutar -- ama tek ozellikte Cohen d
en fazla 0,97. Gercek surucu derinlik: ply medyani 48 vs 26, pip >= 160
payi %25,5 vs %11,3, pip < 60 payi %9,0 vs %18,8, toplanmis checker
0,02 vs 0,77. gnubg 2-ply muhafazakar bir priming/back-game uslubu
oynuyor ve oyunlari uzatiyor; model prime kurup checker kaciriyor ve
oyunlari erken bitiriyor. Korpus, modelin seyrek ugradigi uzun-oyun
kuyrugunu fazla temsil ediyor.

## 5. Sonraki adim

Oncelik sirasi:

1. **Ikinci DAgger turu.** P ile yeniden 20k pozisyon topla (tohum
   20261213), etiketle, karistir, yeniden egit. Tek degisken ayni
   kalir. Beklenti: 1,82x -> ~1,4x.
2. **Pay supurmesi.** %14,5 yerine %30 ve %50. Uc kol, ayni tarif.
3. **Bearoff'u olcume kat.** Kapi 2'yi bearoff dahil raporla; korpus
   karsilastirmasi icin faz-dengeli alt kume ayri kalsin.
4. **Ucuncu turdan sonra dur.** DAgger azalan getiri gosterir; 3 turdan
   sonra kalan bosluk baska bir seydir (kapasite, hedef, arama).

## 6. Kalan risk

- **n = 1000 iki sette de.** Contact farki [-0,007552, -0,002193],
  saglam. Ama bar ve race berabere; onlarin isareti belirsiz.
- **Kapi 1 esigi keyfi.** 0,006494 vs 0,0065. Esdegerlik okumasina
  guvenilmeli, esige degil.
- **Egitim/val kumesi degisti.** P'nin valTop1'i (0,8254) N'ninkinden
  (0,8389) dusuk, valCe'si (0,1207) yuksek -- ama val kumesi artik
  zor self-play pozisyonlari iceriyor. Bu sayilar **karsilastirilamaz**.
  valValueMse tersine iyilesti (0,0319 vs 0,0348); o da ayni nedenle
  karsilastirilamaz.
- **Tek tur, tek tohum, tek tarif.** Tohum 0. Egitim varyansi
  olculmedi.
- **Sizinti filtresi yalnizca hash tabanli.** 1000 korpus hash'i
  dislandi, ama yakin komsu pozisyonlar kalabilir.
- **gnubg 0-ply bir taban, hedef degil.** 1,82x "gnubg 0-ply'den kotu"
  demek; dunya sampiyonlugu icin olcut 2-ply ve uzeri.
- **`dist` hedefi yalnizca en iyi aday icin var** (F8-38'den devir).
  Aday-bazli 6 sinifli dagitim hala en guclu takip isi.

## 7. Dosyalar

- `dagger.py` -- pozisyon toplayici (`gen` alt komutu)
- `run_f840.ps1` -- 9 adimli surucu (etiketleme dahil)
- `run_f840b.ps1` -- adim 4-9 (etiketleme bittikten sonra)
- `dagger_stats.json` -- toplama istatistigi
- `feature_decode.json` -- ayirt edici ozellik cozumu + derinlik profili
- `er_P_1000.json`, `er_N_1000.json` -- taze self-play ER (n = 1000)
- `control_P_1000.json`, `control_N_1000.json` -- gnubg 0-ply kontrolu
- `value_diag_P.json` -- korpus teshisi (P)
- `train_report_P.json` -- egitim raporu
- `all_dagger_merge.json` -- birlestirme istatistigi

Ayrinti: `PHASES.md` 94, `ARCHITECTURE.md` 99, `ASSUMPTIONS.md` F8-40.1.