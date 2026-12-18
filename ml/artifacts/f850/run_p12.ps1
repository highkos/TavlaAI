# F8-50.29: DAgger tur 6 korpusu (all_dagger6.npz) ile P12 egitimi ve olcumu.
#
# Tek degisken korpus buyuklugu: 380056 -> 578118 pozisyon (%52,1). Recete
# P8/P9/P10/P11 ile birebir ayni. Olcum onbellekteki 6811 vakalik gnubg
# 2-ply referansina karsi (er_score.py) + P8'e karsi esli bootstrap.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$data = "$run/all_dagger6.npz"
$cache = "$run/er_ref_8505.json"
$dir = "$run/P12_gammon"

if (-not (Test-Path $data)) {
	Write-Output "DURDURULDU: $data yok -- once run_dagger6.ps1"
	exit 1
}

Write-Output "=== F8-50.29 P12 basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null

& $py ml/phase_experts.py train `
	--data $data --out-dir $dir `
	--profile large --symmetry --symmetry-mode higgins-value --steps 500000 --lr 0.001 --batch 32 `
	--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
	--value-target cand --value-listwise-weight 0.5 `
	--value-listwise-temperature 0.05 `
	--val-fraction 0.1 --patience 0 --eval-every 1000 `
	--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
	--seed 0 --device cuda --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }
Write-Output "egitim bitti $(Get-Date -Format o)"

& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
	--output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }

if (-not (Test-Path $cache)) {
	Write-Output "DURDURULDU: $cache yok -- once er_ref_cache.py"
	exit 1
}

& $py ml/artifacts/f850/er_score.py --cache $cache --selfplay ml/runs/f850/selfplay_big.json `
	--models "$dir/model.onnx" "$run/P8_gammon/model.onnx" "$run/P9_gammon/model.onnx" `
	--out "$run/er_score_P12.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER"; exit 1 }

& $py ml/artifacts/f850/er_power_report.py "$run/er_score_P12.json" `
	--base P8_gammon --out "$run/er_report_P12.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: esli bootstrap"; exit 1 }

& $py ml/artifacts/f850/er_compare.py "$run/er_score_P11.json" P11_gammon `
	"$run/er_score_P12.json" P12_gammon --out "$run/er_compare_P12_P11.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: P12 - P11"; exit 1 }

Write-Output "=== F8-50.29 P12 TAMAM $(Get-Date -Format o) ==="