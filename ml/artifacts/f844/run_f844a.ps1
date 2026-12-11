# F8-44 asama A: egitim butcesi merdiveni (P4).
#
# F8-43'te her arm 40.000 adimda durduruldu ve valCe hala dusuyordu:
#   P3c  bestStep 39000/40000, valCe 0.126677
#   P3d  bestStep 40000/40000, valCe 0.123839  <- en iyi adim SON adim
# trainCe ~= valCe (0.1223 vs 0.1267) oldugu icin asiri ogrenme yok; model
# yetersiz egitilmis. Bu, F8-42/F8-43'in "kontrol kapisi ile ppg ters" bulgusunun
# olasi tek aciklamasi: butun arm'lar ayni erken noktada durduruldu ve farklar
# gurultuden ibaret.
#
# Tek degisken: adim sayisi 40000 -> 200000. Korpus P3c ile ayni (all_dagger3c).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f844"
$dir = "$run/P4_gammon"
$eval = "ml/runs/f840/selfplay_eval.json"

Write-Output "=== F8-44a basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $py ml/phase_experts.py train `
    --data "ml/runs/f843/all_dagger3c.npz" --out-dir $dir `
    --profile large --symmetry --symmetry-mode higgins-value --steps 200000 --lr 0.001 --batch 32 `
    --value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.1 `
    --value-target cand --value-listwise-weight 0.5 `
    --value-listwise-temperature 0.05 `
    --val-fraction 0.1 --patience 0 --eval-every 1000 `
    --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
    --seed 0 --device cuda
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }
Write-Output "egitim bitti $(Get-Date -Format o)"

& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
    --output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }
Write-Output "ihracat bitti $(Get-Date -Format o)"

& $py ml/value_diag.py --model "$dir/model.onnx" `
    --corpus ml/artifacts/reference_corpus_v3.json --split all `
    --cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case `
    --out "$dir/value_diag.json" --md "$dir/value_diag.md"
Write-Output "value_diag bitti $(Get-Date -Format o)"

& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay "$eval" `
    --limit 1000 --plies 2 --seed 4242 --out "$run/er_P4_1000.json"
Write-Output "ER bitti $(Get-Date -Format o)"

& $py ml/runs/f839/gnubg_control.py --selfplay "$eval" --model "$dir/model.onnx" `
    --limit 1000 --seed 20261210 --bearoff-share 0.14 --out "$run/control_P4_bearoff.json"
Write-Output "bearoff kontrol bitti $(Get-Date -Format o)"

Write-Output "=== F8-44a TAMAM $(Get-Date -Format o) ==="