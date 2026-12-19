# Genel egitim + olcum surucusu (P13+). run_p12.ps1'in parametreli hali.
#
# Kullanim:
#   .\run_train.ps1 -Tag P13 -Data ml/runs/f850/all_dagger7.npz -Compare P12
#
# Recete P8/P9/P10/P11/P12 ile birebir ayni; tek degisken korpus.
param(
	[string]$Tag = "P13",
	[string]$Data = "ml/runs/f850/all_dagger7.npz",
	[string]$Compare = "P12",
	[string]$CompareDir = "P12_gammon"
)
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$cache = "$run/er_ref_8505.json"
$dir = "$run/${Tag}_gammon"

if (-not (Test-Path $Data)) { Write-Output "DURDURULDU: $Data yok"; exit 1 }

Write-Output "=== $Tag basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null

& $py ml/phase_experts.py train `
	--data $Data --out-dir $dir `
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

if (-not (Test-Path $cache)) { Write-Output "DURDURULDU: $cache yok"; exit 1 }

& $py ml/artifacts/f850/er_score.py --cache $cache --selfplay ml/runs/f850/selfplay_big.json `
	--models "$dir/model.onnx" "$run/P8_gammon/model.onnx" "$run/P9_gammon/model.onnx" `
	--out "$run/er_score_$Tag.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER"; exit 1 }

& $py ml/artifacts/f850/er_power_report.py "$run/er_score_$Tag.json" `
	--base P8_gammon --out "$run/er_report_$Tag.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: esli bootstrap"; exit 1 }

& $py ml/artifacts/f850/er_compare.py "$run/er_score_$Compare.json" $CompareDir `
	"$run/er_score_$Tag.json" "${Tag}_gammon" --out "$run/er_compare_${Tag}_$Compare.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $Tag - $Compare"; exit 1 }

Write-Output "=== $Tag TAMAM $(Get-Date -Format o) ==="