# F8-44 asama B: P4 ppg olcumu (200.000 adim, P3c korpusu).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f844"
$dir = "$run/P4_gammon"

Write-Output "=== F8-44b basladi $(Get-Date -Format o) ==="
& $py ml/vs_gnubg.py --model "$dir/model.onnx" --games 2000 --path policy `
    --gnubg-plies 0 --seed 2026 --workers 2 `
    --out "$run/ppg_P4.json" --markdown "$run/ppg_P4.md"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ppg"; exit 1 }
Write-Output "=== F8-44b TAMAM $(Get-Date -Format o) ==="