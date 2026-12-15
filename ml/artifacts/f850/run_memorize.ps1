# F8-50.10: kapasite duvari mi, optimizasyon mu? -- ezberleme testi.
#
# F8-49.4 in-sample ER'i 0,0035 olctu: model **egitim kumesini bile** tam
# oturtamiyor (etiket tavani 0,000026, yani 135x). Bu iki seyden biri:
#   (a) kapasite/ozellik siniri  -> daha fazla veri veya daha derin etiket bos
#   (b) optimizasyon/hedef uyumsuzlugu -> kaybi degistirmek gerekir
#
# Ayirt etmenin en keskin yolu: modeli **kucuk** bir kumede ezberlemeye
# calistirmak. 5000 pozisyon, 642K parametreli `large` icin fazlasiyla az.
#   * in-sample ER ~ 0'a inerse  -> kapasite yeterli, sorun (b)
#   * inmezse                    -> kapasite duvari, sorun (a)
#
# Ayni recete (T=0,05), tek fark veri kumesi ve adim sayisi.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/mem"
$full = "ml/runs/f850/all_dagger3c_v2m.npz"
$small = "ml/runs/f850/mem5000.npz"

if (-not (Test-Path $small)) {
	& $py ml/artifacts/f850/subset_corpus.py --corpus $full --limit 5000 --out $small
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: alt kume"; exit 1 }
}

Write-Output "=== F8-50.10 basladi $(Get-Date -Format o) ==="
$dir = "$run/large"
New-Item -ItemType Directory -Force -Path $dir | Out-Null

# 40000 adim / batch 32 = 1,28M ornek = 5000 pozisyonun ~256 gecisi.
& $py ml/phase_experts.py train `
	--data $small --out-dir $dir `
	--profile large --symmetry --symmetry-mode higgins-value --steps 40000 --lr 0.001 --batch 32 `
	--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
	--value-target cand --value-listwise-weight 0.5 `
	--value-listwise-temperature 0.05 `
	--val-fraction 0.0 --patience 0 --eval-every 2000 `
	--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
	--seed 0 --device cuda --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }

& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
	--output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }

# Ezberleme: ayni 5000 pozisyonun tamami.
& $py ml/artifacts/f849/insample_er.py --corpus $small --limit 5000 --seed 7 `
	--models "$dir/model.onnx" --out "$run/insample_mem5000.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: in-sample ER"; exit 1 }

# Karsilastirma: ayni model, egitimde **gormedigi** tam korpus.
& $py ml/artifacts/f849/insample_er.py --corpus $full --limit 2000 --seed 7 `
	--models "$dir/model.onnx" --out "$run/insample_full.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: tam korpus ER"; exit 1 }

Write-Output "=== F8-50.10 TAMAM $(Get-Date -Format o) ==="
