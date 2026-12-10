# F8-40 adim 4-9: egitim + olcum (etiketleme tamamlandi)
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f840"
$dir = "$run/P_dagger"

Write-Output "=== F8-40b basladi $(Get-Date -Format o) ==="

New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $py ml/phase_experts.py train `
    --data "$run/all_dagger.npz" --out-dir $dir `
    --profile large --symmetry --symmetry-mode higgins-value --steps 40000 --lr 0.001 --batch 32 `
    --value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.1 `
    --value-target cand --value-listwise-weight 0.5 `
    --value-listwise-temperature 0.05 `
    --val-fraction 0.1 --patience 0 --eval-every 500 `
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

& $py ml/runs/f839/selfplay_shift.py gen --model "$dir/model.onnx" --games 60 --seed 20261212 `
    --out "$run/selfplay_P.json"
& $py ml/runs/f839/selfplay_shift.py gen --model ml/artifacts/f838/champion_N.onnx --games 60 --seed 20261212 `
    --out "$run/selfplay_eval.json"
Write-Output "self-play seti bitti $(Get-Date -Format o)"

& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay "$run/selfplay_eval.json" `
    --limit 250 --plies 2 --seed 4242 --out "$run/er_P.json"
& $py ml/runs/f839/selfplay_shift.py er --model ml/artifacts/f838/champion_N.onnx --selfplay "$run/selfplay_eval.json" `
    --limit 250 --plies 2 --seed 4242 --out "$run/er_N_eval.json"
Write-Output "ER bitti $(Get-Date -Format o)"

& $py ml/runs/f839/gnubg_control.py --selfplay "$run/selfplay_eval.json" --model "$dir/model.onnx" `
    --limit 250 --out "$run/control_P.json"

Write-Output "=== F8-40b TAMAM $(Get-Date -Format o) ==="