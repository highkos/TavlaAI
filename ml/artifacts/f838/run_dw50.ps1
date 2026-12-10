# F8-38 ek kol: dist_weight = 5.0 (egri dizisi)
# Trend monoton: ALL deger ER 0,009913 (dw=0) -> 0,009247 (0,5) -> 0,008149 (2,0).
# Mars kovasi Spearman 0,323 -> 0,545 -> 0,599. Dizinin ucundayiz; diziyi bul.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\Program Files\Python310\python.exe"

$dir = "ml/runs/f838/O_dw50"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Write-Output "=== O_dw50 egitim ==="
& $py ml/phase_experts.py train `
    --data ml/runs/f820/split/all.npz --out-dir $dir `
    --profile large --symmetry --symmetry-mode higgins-value --steps 40000 --lr 0.001 --batch 32 `
    --value-weight 1.0 --dist-weight 5.0 --policy-temperature 0.1 `
    --value-target cand --value-listwise-weight 0.5 `
    --value-listwise-temperature 0.05 `
    --val-fraction 0.1 --patience 0 --eval-every 500 `
    --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
    --seed 0 --device cuda
if ($LASTEXITCODE -ne 0) { Write-Output "EGITIM BASARISIZ"; exit 1 }

Write-Output "=== O_dw50 ONNX ==="
& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
    --output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "IHRACAT BASARISIZ"; exit 1 }

Write-Output "=== O_dw50 value_diag ==="
& $py ml/value_diag.py --model "$dir/model.onnx" `
    --corpus ml/artifacts/reference_corpus_v3.json --split all `
    --cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case `
    --out "$dir/value_diag.json" --md "$dir/value_diag.md"
Write-Output "=== O_dw50 bitti ==="