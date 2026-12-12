# F8-45 asama A: P4 vs gnubg 2-ply -- gercek hedef mesafesi.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f845"

Write-Output "=== F8-45a basladi $(Get-Date -Format o) ==="
& $py ml/vs_gnubg.py --model "ml/artifacts/f844/champion_P4.onnx" --games 2000 --path policy `
    --gnubg-plies 2 --seed 2026 --workers 2 `
    --out "$run/ppg_P4_2ply.json" --markdown "$run/ppg_P4_2ply.md"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: 2ply"; exit 1 }
Write-Output "=== F8-45a TAMAM $(Get-Date -Format o) ==="