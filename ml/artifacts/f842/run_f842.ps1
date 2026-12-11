# F8-42b: dist_weight supurmesi (all_dagger2 korpusu uzerinde)
#
# F8-38 dist_weight = 2.0'yi N uzerinde diz noktasi olarak belirledi.
# F8-40 ve F8-41 ayni degeri DAgger korpusunda kullandi ve gecirdi. Bu
# supurme 2.0'nin 158.370 pozisyonluk yeni veride de dogru oldugunu
# test eder: 1.0 ve 3.0. Referans P2 (dist_weight 2.0, ayni veri).
#
# Tek degisken: --dist-weight. Veri, tarif, tohum ayni.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f842"
$eval = "ml/runs/f840/selfplay_eval.json"
New-Item -ItemType Directory -Force -Path $run | Out-Null

Write-Output "=== F8-42b basladi $(Get-Date -Format o) ==="

foreach ($dw in @("1.0", "3.0")) {
    $tag = "dw" + ($dw -replace "\.", "")
    $dir = "$run/$tag"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Output "--- $tag basladi $(Get-Date -Format o)"

    & $py ml/phase_experts.py train `
        --data "ml/runs/f841/all_dagger2.npz" --out-dir $dir `
        --profile large --symmetry --symmetry-mode higgins-value --steps 40000 --lr 0.001 --batch 32 `
        --value-weight 1.0 --dist-weight $dw --policy-temperature 0.1 `
        --value-target cand --value-listwise-weight 0.5 `
        --value-listwise-temperature 0.05 `
        --val-fraction 0.1 --patience 0 --eval-every 500 `
        --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
        --seed 0 --device cuda
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim $tag"; exit 1 }
    Write-Output "egitim bitti $(Get-Date -Format o)"

    & $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
        --output-version 2 --profile large
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat $tag"; exit 1 }

    & $py ml/value_diag.py --model "$dir/model.onnx" `
        --corpus ml/artifacts/reference_corpus_v3.json --split all `
        --cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case `
        --out "$dir/value_diag.json" --md "$dir/value_diag.md"

    & $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay "$eval" `
        --limit 1000 --plies 2 --seed 4242 --out "$run/er_${tag}_1000.json"

    Write-Output "--- $tag bitti $(Get-Date -Format o)"
}

Write-Output "=== F8-42b TAMAM $(Get-Date -Format o) ==="