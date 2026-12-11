# F8-43 asama G: P3d ppg olcumu (gnubg 0-ply, 2000 oyun, seed 2026).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f843"
Write-Output "=== F8-43g ppg basladi $(Get-Date -Format o) ==="
& $py ml/vs_gnubg.py --model "$run/P3d_gammon/model.onnx" --games 2000 --path policy `
    --gnubg-plies 0 --seed 2026 --workers 2 `
    --out "$run/ppg_P3d.json" --markdown "$run/ppg_P3d.md"
Write-Output "=== F8-43g TAMAM $(Get-Date -Format o) ==="