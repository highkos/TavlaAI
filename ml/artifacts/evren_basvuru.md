# EVREN GPU Kaynağı Başvurusu — TavlaAI

> **DURUM (F8-50.42): KULLANILMIYOR.** Başvuru yapıldı, platform uygun
> bulunmadı. Eğitim Kaggle üzerinden yürür; güncel kılavuz KAGGLE.md.
> Bu dosya tarihsel kayıt olarak kalır.

> Bu dosya, EVREN Kaşifi (`/kasif`) formuna veya `ssyz@ssb.gov.tr` adresine
> gönderilecek başvuru metnidir. Köşeli parantezli alanlar doldurulmalıdır.
> Teknik dayanak: `ROADMAP.md`, `EVREN.md`, `Faz 6.md` §4.

---

**Kime:** T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı — EVREN Platformu
**Konu:** EVREN GPU kaynağı başvurusu — açık kaynak tavla motoru (TavlaAI)
**Tarih:** [TARİH]

---

## 1. Özet

TavlaAI, açık kaynak olarak geliştirilen bir tavla (backgammon) yapay zekâ
motorudur. Hedefi, insan dünya şampiyonu seviyesine (gnubg 2-ply referansına
karşı ER < 0,02; 3-ply'de < 0,01) ulaşmaktır. Motor şu an gnubg 2-ply'a karşı
−0,10 ppg seviyesindedir (ileri-orta insan). Kalan en büyük darboğaz **veri
üretimi ve büyük ağ eğitimi**dir; bu ikisi EVREN'in H200 kapasitesiyle
ölçeklenebilir.

**Talep:** Başlangıç için 1 düğüm (8× H200) üzerinde **20 GPU-saatlik pilot**;
pilot başarılı olursa 3 ay içinde toplam **200 GPU-saat** (1–8 düğüm).

---

## 2. Proje

| Alan | Değer |
|---|---|
| Ad | TavlaAI |
| Depo | https://github.com/highkos/TavlaAI (açık kaynak) |
| Kapsam | Tavla motoru: C# arama + PyTorch eğitim + ONNX çıkarım + ölçüm hattı |
| Durum | Faz 8 — damıtma ile gnubg 2-ply seviyesinde politika |
| Ticari amaç | Yok; araştırma ve açık kaynak |

---

## 3. Mevcut durum (ölçülen)

| Ölçüt | Değer |
|---|---|
| self-play ER (6811 vaka, gnubg 2-ply hakem) | 0,002936 |
| `reference_corpus_v3` ER (1000 vaka) | 0,006548 |
| ppg (2000 oyun, gnubg 2-ply, küpsüz para) | −0,1060 … −0,1360 |
| Kazanma oranı | %46,3 |
| Ağ | `large` 221-512-512-512, 642 567 parametre |
| Eğitim donanımı | 1× GTX 1650 (4 GB), 12 mantıksal çekirdek |

**Neden EVREN:** 3-ply etiket üretimi yerel makinede 198 saat sürüyor ve
kayıplı (1000 pozisyonun 122'si zaman aşımına düşüyor). 10⁶ pozisyonluk korpus
ve 10⁶–5×10⁶ parametreli ağ yerel donanımla üretilemiyor.

---

## 4. Talep

| Aşama | Kaynak | Süre | GPU-saat |
|---|---|---|---|
| Pilot (H0–H1) | 1 düğüm (8× H200) | 1 gün | 20 |
| Ölçekli eğitim (H2) | 1–4 düğüm | 1 hafta | 60 |
| Derin damıtma (H3) | 4–8 düğüm | 2 hafta | 120 |
| **Toplam** | | **3 ay** | **200** |

Erişim yolu tercihi: **Eğitim işi (Slurm)**; yedek olarak GPU rezervasyonu.
Kendi Apptainer imajımız hazırdır (python 3.10, torch CUDA 12.x, onnx,
onnxruntime-gpu, numpy, .NET 8/10 runtime).

---

## 5. Teknik gerekçe

1. **H200'ü "daha hızlı eğitim" için değil, veri üretimi ve büyük ağ için
   istiyoruz.** Mevcut ağ 642 567 parametre; H200'ün 989 TFLOPS bf16'sı bu ağ
   için anlamsızdır. Değeri, 64 GPU ile paralel self-play veri üretimi ve
   10⁶–5×10⁶ parametreli ağların eğitilebilmesidir.
2. **Veri üretimi CPU işidir; GPU'yu buna harcamayacağız.** Kendi C# self-play
   üretecimizi `linux-x64` self-contained olarak taşıyacağız (veriyi değil,
   üreteci).
3. **Kod taşınabilir.** Hiçbir kod yolu `if (evren)` içermez; fark yalnızca
   konfigürasyondadır. Aynı kod yerel GTX 1650'de de çalışır.
4. **Ön-kontrol kapısı var.** `ml/preflight.py --gpu` çıkış kodu 0 olmadan
   ücretli GPU başlatılmaz; her uzun koşu denetim noktalıdır ve `--resume` ile
   kaldığı yerden devam eder.

---

## 6. İş paketleri ve maliyet

| İş | İçerik | GPU-saat |
|---|---|---|
| H0 | Preflight + Apptainer imajı + smoke test | < 0,05 |
| H1 | 100k pozisyon, `xlarge` profil, 5 tohum | 2–5 |
| H2 | 10⁶ pozisyon, 200 iterasyon, `large`/`xlarge` → ER < 0,02 | 8–16 |
| H3 | 10⁶ pozisyon, 200 iterasyon, `xlarge` + depth-3 distill → ER < 0,01 | 32–64 |

Veri üretimi ve ppg ölçümü CPU'da yapılır; GPU yalnızca eğitime ayrılır.

---

## 7. Zaman planı

| Hafta | İş |
|---|---|
| 1 | Erişim + H0 (preflight, imaj, smoke test) |
| 2–3 | H1 (100k pozisyon, `xlarge` tekrar) |
| 4–6 | H2 (10⁶ pozisyon, ölçekli eğitim) |
| 7–10 | H3 (derin damıtma) |
| 11–12 | Raporlama, model ihracı, açık kaynak yayın |

---

## 8. Çıktılar ve taahhütler

- Eğitilmiş model (ONNX) ve eğitim kodları açık kaynak olarak yayımlanacak.
- Ölçüm sonuçları (ER, ppg, kalibrasyon) şeffaf biçimde raporlanacak;
  negatif sonuçlar da yayımlanacak.
- EVREN kaynağı yalnızca bu proje için kullanılacak; ticari amaç güdülmeyecek.
- Kullanım raporu (GPU-saat, iş paketi, sonuç) başvuru sahibine iletilecek.

---

## 9. İletişim

| Alan | Değer |
|---|---|
| Ad Soyad | [AD SOYAD] |
| E-posta | [E-POSTA] |
| Telefon | [TELEFON] |
| Kurum (varsa) | [KURUM] |
| GitHub | https://github.com/highkos/TavlaAI |

---

## Ek — Başvuru öncesi kontrol listesi

- [ ] `ml/preflight.py --gpu` yerelde `HAZIR` veriyor mu?
- [ ] Apptainer imajı (`tavla.sif`) hazır mı? (`EVREN.md` §1)
- [ ] C# self-play `linux-x64` self-contained yayını alındı mı?
- [ ] `EVREN.md` §9 (100k plan) ve §10 (3T değer hedefi) gözden geçirildi mi?
- [ ] Köşeli parantezli alanlar dolduruldu mu?