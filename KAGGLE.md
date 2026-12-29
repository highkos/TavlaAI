# KAGGLE (GPU) calisma kilavuzu

Bu belge, egitimi **Kaggle** GPU'sunda calistirmak icin gereken adimlari,
kota butcesini ve kesintiye dayaniklilik kurallarini tanimlar. Amac: haftada
30 GPU-saatini **hatasiz** harcamak.

EVREN platformu kullanilmayacak (F8-50.42). `EVREN.md` tarihsel kayit olarak
kalir; oradaki on-kontrol, antisimetri kapisi ve ppg bolumleri hala gecerli
ve bu belge onlara atif yapar.

Ilgili kararlar: `ASSUMPTIONS.md` F8-50.42, F7-116 (mimari antisimetri),
F7-118 (egitim denetim noktasi), F7-119 (on-kontrol).

---

## 0. Altin kurallar

1. **On-kontrol gecmeden egitim baslatilmaz.** Kernel ilk is olarak
   `ml/preflight.py --gpu` calistirir; cikis kodu `0` degilse egitim
   baslamaz ve kernel hata ile doner.
2. **Her kosu tek oturuma sigar.** Kaggle oturumu 12 saattir. 500K adim
   T4'te ~4-5 saat; iki tohum paralel ~8-10 saat. Sigmiyorsa adim sayisini
   bol, oturumu zorlama.
3. **Veri uretimi ve olcum yerelde.** gnubg Kaggle imajinda yok; etiketleme,
   DAgger self-play, ER ve ppg olcumleri yerel CPU'da kalir. GPU yalnizca
   egitim icindir.
4. **Tek tohum karar icin yetmez.** En az 5 tohum; karar tohum-ortalamasi ve
   eslestirilmis bootstrap ile verilir (R-E kurali).
5. **`ml/runs/` git'e girmez.** Kalici olmasi gereken raporlar
   `ml/artifacts/` altina yazilir.

---

## 1. Hesap ve API (tek sefer)

1. kaggle.com hesabi ac; **telefon dogrulamasi** yap (GPU ve internet icin
   on kosul).
2. Settings -> API -> "Create New Token" -> `kaggle.json` iner.
3. Dosyayi `%USERPROFILE%\.kaggle\kaggle.json` altina koy.
4. `python -m pip install kaggle`
5. Dogrula: `kaggle config view`

`kaggle.json` bir kimlik bilgisidir; **depoya girmez**, `ml/runs/` altina da
kopyalanmaz.

---

## 2. Kaggle sinirlari

| Sinir | Deger |
| --- | --- |
| GPU | T4 x2 (2 x 16 GB) veya P100 (16 GB) |
| Kota | ~30 GPU-saat/hafta (Cumartesi 00:00 UTC sifirlanir) |
| Oturum | en fazla 12 saat (script kernel) |
| Bos bekleme | ~20 dk (etkilesimli oturum) |
| RAM | ~30 GB |
| Disk | `/kaggle/working` ~20 GB, `/kaggle/input` salt okunur |
| Internet | varsayilan KAPALI (telefon dogrulamasi ile acilir) |
| Veri seti | ozel, 200 GB'a kadar |

Bu degerler hesap turune gore degisebilir; ilk kosuda `kaggle kernels status`
ciktisindaki kota satirini not et.

---

## 3. Is bolumu: ne nerede kosar

| Is | Nerede | Neden |
| --- | --- | --- |
| gnubg etiketleme | yerel CPU | gnubg Kaggle imajinda yok |
| DAgger self-play | yerel CPU (12 cekirdek) | Kaggle CPU 4 vCPU, ~3x yavas |
| Egitim | **Kaggle GPU** | 16 GB VRAM, T4 x2 |
| ONNX ihracati | Kaggle (kernel icinde) | checkpoint orada |
| ER / ppg olcumu | yerel CPU | gnubg gerekir |

Kaggle'in kazanci hiz degil **VRAM + paralellik**: GTX 1650 4 GB'da `xlarge`
(1024,1024,512) ve buyuk batch OOM'a yakin; T4 16 GB'da rahat. T4 x2 ile iki
tohum paralel kosar (ayni GPU-saati, yarim duvar saati).

---

## 4. Veri seti (bir kez, sonra surum)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ml\artifacts\kaggle\build_dataset.ps1 `
    -User KAGGLECI_KULLANICI_ADI -Data ml\runs\f850\all_dagger7.npz
kaggle datasets create -p ml\runs\kaggle\dataset --dir-mode zip
```

`--dir-mode zip` **zorunlu**: varsayilan `skip` alt klasorleri atlar ve
"Please upload at least one file" hatasi verir. Yukleme `data.zip` (~280 MB),
`ml.zip`, `tools.zip` olarak gider; kernel bunlari acar (`ensure_extracted`).

Paket: `ml/**/*.py` (runs/tests haric), `tools/reference_gen.py`,
`data/<npz>`, `wheels/*.whl`, `dataset-metadata.json`. Boyut ~336 MB
(all_dagger7 + 4 tekerlek).

`wheels/` icinde `onnxruntime` cp313 tekerlegi ve 3 kucuk bagimliligi
(`flatbuffers`, `protobuf`, `packaging`) durur. Kaggle imajinda
`onnxruntime` yok ve internet kapali; kernel acilista tekerlegi
`pip install --no-index --find-links` ile kurar (`ensure_onnxruntime`).
Tekerlekleri yenilemek icin:

```powershell
pip download onnxruntime --platform manylinux_2_28_x86_64 `
    --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 `
    --python-version 3.13 --implementation cp --abi cp313 `
    --only-binary=:all: -d ml\runs\kaggle\wheels
```

`numpy` tekerlegi **indirilmez** (imajda 2.1.3 var, ezilmemeli).

Yeni korpus icin ayni komut + `kaggle datasets version -p ml\runs\kaggle\dataset --dir-mode zip -m "..."`.

Internet kapali oldugu icin `git clone` yapilamaz; kod da veri setinin
icindedir. EVREN'deki "veriyi degil ureteci tasi" kurali burada gecerli
degil: korpus 309 MB ve tek dosya, tasimak ucuz.

---

## 5. Egitim kernelini gonder

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ml\artifacts\kaggle\push_kernel.ps1 `
    -User KAGGLECI_KULLANICI_ADI -Out P18_gammon -Profile large -Steps 500000 `
    -Seeds "0,1" -Wait -Download
```

Betik `ml/runs/kaggle/kernel/` altinda `train_kernel.py` (CONFIG blogu
doldurulmus) + `kernel-metadata.json` uretir, `kaggle kernels push` yapar,
`-Wait` ile 60 sn'de bir durum yoklar, `-Download` ile ciktiyi
`ml/runs/kaggle/output/<Out>/` altina indirir.

Kernel icindeki sira:

1. veri setinde `ml/phase_experts.py` ve `<npz>` bulunur
2. GPU raporu (`torch.cuda.get_device_properties`)
3. `ml/preflight.py --gpu --data <npz> --out-dir /kaggle/working`
4. her tohum icin `ml/phase_experts.py train` (recete P12/P16/P17 ile ayni)
5. `ml/export_onnx.py --output-version 2`
6. `kaggle_summary.json`

Cikti: `model.onnx`, `train_report.json`, `kaggle_summary.json`.

---

## 6. Kota butcesi (30 GPU-saat/hafta)

| Is | Kosu | GPU-saat |
| --- | --- | --- |
| K0 | preflight + 100K adimlik smoke | ~0,5 |
| K1 | 500K adim, `large`, 1 tohum | ~4-5 |
| K2 | 500K adim, `large`, 2 tohum paralel (T4 x2) | ~8-10 |
| K3 | 500K adim, `xlarge`, 1 tohum | ~6-8 |

Haftalik plan: K1 x2 + K2 x1 = ~18 GPU-saat; kalan ~12 GPU-saat yeni kol
denemelerine. Kota Cumartesi 00:00 UTC'de sifirlanir.

`xlarge` (1024,1024,512) yalnizca 16 GB VRAM'de rahat; GTX 1650'de denenmedi.

---

## 7. Is paketleri

| Is | Icerik | On kosul | Cikti |
| --- | --- | --- | --- |
| K0 | preflight + 100K smoke | veri seti | `kaggle_summary.json` |
| K1 | 500K, `large`, tohum 0 | K0 | `model.onnx` |
| K2 | 500K, `large`, tohum 0+1 | K1 | iki model |
| K3 | 500K, `xlarge`, tohum 0 | K2 | `xlarge` model |

Her model indikten sonra **yerelde** olculur:
`ml/artifacts/f850/er_score_path.py` (self-play ER) ve `ml/value_diag.py`
(refv3). Karar kurali: eslestirilmis bootstrap + en az 5 tohum.

---

## 8. Kesinti ve devam

* Kernel 12 saatte kesilirse `checkpoint.pt` ciktida kalir (basarili kosuda
  silinir). Indir, veri setine ekle, ayni kernel'i `--resume` ile tekrar
  gonder.
* `--checkpoint-every 5000` zaten acik; `--resume` de acik.
* Kota bitince kernel `error` ile doner; ertesi hafta ayni komut.

---

## 9. Ariza giderme

| belirti | neden | cozum |
| --- | --- | --- |
| `veri setinde ml/phase_experts.py bulunamadi` | `dataset_sources` yanlis | `kernel-metadata.json` `dataset_sources` = `<user>/tavlaai-code` |
| `veri setinde <npz> bulunamadi` | `-Data` adi pakette yok | `build_dataset.ps1 -Data ...` tekrar |
| `CUDA yok` | `enable_gpu` false | `kernel-metadata.json` `enable_gpu: true` |
| `kaggle: command not found` | CLI kurulu degil | `python -m pip install kaggle` |
| `401 Unauthorized` | `kaggle.json` yok/yanlis | `%USERPROFILE%\.kaggle\kaggle.json` |
| kernel `error`, log bos | preflight FAIL | Kaggle arayuzunde log sekmesine bak |
| `CUDAExecutionProvider yok` | onnxruntime CPU tekerlegi | `preflight` WARN verir; egitim torch ile surer |
| `No module named 'onnxruntime'` | imajda yok, internet kapali | `wheels/` tekerlegi veri setinde olmali; kernel `ensure_wheels` ile kurar |
| `No module named 'onnxscript'` | torch 2.11 dynamo ihracati ister, imajda yok | `wheels/` icinde `onnxscript`+`onnx_ir`+`ml_dtypes`+`typing_extensions` olmali |
| CPU kernel 200 adimda 69 dk | 4 vCPU, adim basina ~20 sn | CPU yalnizca boru hatti dogrulamasi; egitim GPU'da |
| `tohum N: egitim -9 ile dondu` | iki tohum paralel, veri 14,7 GB RAM x2 -> OOM (SIGKILL) | kernel `parallel_limit()` RAM'e gore siraya alir; `-9` alan tohum tek basina yeniden denenir |
| `QUEUED` uzun suruyor | paylasimli GPU havuzu; yeni hesapta 30-60 dk normal | bekleyin; ayni kernel icin yeni surum push etmeyin (kuyruk sifirlanir) |
| `CANCEL_ACKNOWLEDGED` | kosu iptal edilmis (arayuz veya yeni push) | `push_kernel.ps1` ile tekrar gonderin |
| `kaggle.json` "API tokens are supported by CLI >= 1.8.0" | yeni tip tek parca token | eski tip `username`+`key` kullanin; PyPI'da 1.8.0 yok |

---

## 10. EVREN'den farklar

| Konu | EVREN | Kaggle |
| --- | --- | --- |
| Erisim | basvuru + onay | hesap + telefon dogrulamasi |
| Maliyet | ucretli GPU saati | ucretsiz, 30 saat/hafta |
| Oturum | uzun, kesintisiz | 12 saat siniri |
| Kalicilik | paylasimli dosya sistemi | `/kaggle/working` cikti olarak iner |
| Internet | var | yok (varsayilan) |
| gnubg | kurulabilir | yok |
| Veri tasima | "ureteci tasi" | kodu + korpusu veri seti olarak tasi |