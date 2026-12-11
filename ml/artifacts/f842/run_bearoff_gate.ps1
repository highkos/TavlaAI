# F8-42a: bearoff dahil kapi 2 olcumu.
#
# F8-39'dan beri butun ER sayilari bearoff'u disarida birakiyor
# (_balanced_sample yalnizca contact/bar/race secer). Oysa bearoff
# modelin gercek oyununun ~%14'u. Bu kosu ayni self-play setinden
# bearoff dahil 1000 vaka secer (contact 516 / bar 215 / race 129 /
# bearoff 140) ve her kol icin hem gnubg 0-ply hem model ER'sini ayni
# ornek uzerinde raporlar.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f842"
$eval = "ml/runs/f840/selfplay_eval.json"
New-Item -ItemType Directory -Force -Path $run | Out-Null

Write-Output "=== F8-42a bearoff kapisi basladi $(Get-Date -Format o) ==="

$arms = @(
    @{ tag = "N";  model = "ml/artifacts/f838/champion_N.onnx" },
    @{ tag = "P";  model = "ml/runs/f840/P_dagger/model.onnx" },
    @{ tag = "P2"; model = "ml/runs/f841/P2_dagger/model.onnx" }
)
foreach ($a in $arms) {
    Write-Output "--- $($a.tag) $(Get-Date -Format o)"
    & $py ml/runs/f839/gnubg_control.py --selfplay $eval --model $a.model `
        --limit 1000 --seed 20261210 --bearoff-share 0.14 `
        --out "$run/control_$($a.tag)_bearoff.json"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.tag)"; exit 1 }
}

Write-Output "=== F8-42a TAMAM $(Get-Date -Format o) ==="