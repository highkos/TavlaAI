# F8-50c tarama degerlendirmesi: her kol icin terim ayristirmasi.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/sweep"

$models = @()
foreach ($n in @("dw20", "dw05", "dw00", "dw20m")) {
    $ck = "$run/$n/checkpoint.pt"
    if (Test-Path $ck) { $models += "--model"; $models += "$n=$ck" }
}
if ($models.Count -eq 0) { Write-Output "kol yok"; exit 1 }

& $py ml/artifacts/f850/decompose.py `
    --corpus ml/runs/f850/all_dagger3c_v2.npz --limit 1500 --seed 11 `
    @models --out "$run/decompose_sweep.json"