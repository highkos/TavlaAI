# F8-50.7: P8 -- T=0,05 ile tam butce.
#
# F8-50.6 taramasi (60000 adim, v2m) tek anlamli kazanci T=0,05'te buldu:
#   T=0,10 ER 0,005297   T=0,05 ER 0,004410   T=0,03 ER 0,004810
#   T=0,02 ER 0,005363
# Eslesmis bootstrap t05 - t10 = -0,000887, %95 GA [-0,001887, -0,000024].
# T=0,02'de top1 en yuksek (0,8387) ama ER en kotu: keskinlestirme temasta
# felaket hatalari uretiyor (temas +0,000262, yaris -0,000473).
#
# P8 = P7 recetesi, tek degisken --policy-temperature 0,1 -> 0,05.
# Amac: 500000 adimda P5'in ER'ini (0,004183) gecmek.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$dir = "$run/P8_gammon"
$eval = "ml/runs/f840/selfplay_eval.json"
$corpus = "ml/runs/f850/all_dagger3c_v2m.npz"

Write-Output "=== F8-50.7 basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $py ml/phase_experts.py train `
    --data $corpus --out-dir $dir `
    --profile large --symmetry --symmetry-mode higgins-value --steps 500000 --lr 0.001 --batch 32 `
    --value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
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
    --limit 1000 --plies 2 --seed 4242 --out "$run/er_P8_1000.json"
Write-Output "ER bitti $(Get-Date -Format o)"

& $py ml/runs/f839/gnubg_control.py --selfplay "$eval" --model "$dir/model.onnx" `
    --limit 1000 --seed 20261210 --bearoff-share 0.14 --out "$run/control_P8_bearoff.json"
Write-Output "bearoff kontrol bitti $(Get-Date -Format o)"

& $py ml/artifacts/f850/decompose.py --corpus $corpus `
    --model "P8=$dir/checkpoint.pt" --model "P5=ml/runs/f846/P5_gammon/checkpoint.pt" `
    --limit 1500 --seed 11 --out "$run/decompose_P8.json"
Write-Output "decompose bitti $(Get-Date -Format o)"

& $py ml/artifacts/f850/sharpness.py --corpus $corpus `
    --model "P8=$dir/checkpoint.pt" --model "P5=ml/runs/f846/P5_gammon/checkpoint.pt" `
    --limit 1500 --seed 11 --out "$run/sharpness_P8.json"
Write-Output "sharpness bitti $(Get-Date -Format o)"

& $py ml/artifacts/f849/insample_er.py --corpus $corpus --limit 2000 --seed 7 `
    --models "$dir/model.onnx" "ml/runs/f846/P5_gammon/model.onnx" `
    --out "$run/insample_er_P8.json"
Write-Output "insample bitti $(Get-Date -Format o)"

Write-Output "=== F8-50.7 TAMAM $(Get-Date -Format o) ==="