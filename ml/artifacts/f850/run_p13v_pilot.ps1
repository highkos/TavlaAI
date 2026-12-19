# F8-50.31 pilot: deger kafasi listwise agirligi 0,5 -> 2,0 (politika kafasiyla esit).
#
# Tek degisken: --value-listwise-weight. Korpus P12 ile ayni (all_dagger6.npz),
# recete ayni, tohum ayni. 100000 adimlik pilot: deger kafasinin siralama ER'si
# P12'nin 500000 adimlik deger kafasina (0,005090) yaklasirsa tam kosu yapilir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$data = "$run/all_dagger6.npz"
$cache = "$run/er_ref_8505.json"
$dir = "$run/P13v_pilot"

if (-not (Test-Path $data)) { Write-Output "DURDURULDU: $data yok"; exit 1 }

Write-Output "=== F8-50.31 P13v pilot basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null

& $py ml/phase_experts.py train `
	--data $data --out-dir $dir `
	--profile large --symmetry --symmetry-mode higgins-value --steps 100000 --lr 0.001 --batch 32 `
	--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
	--value-target cand --value-listwise-weight 2.0 `
	--value-listwise-temperature 0.05 `
	--val-fraction 0.1 --patience 0 --eval-every 1000 `
	--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
	--seed 0 --device cuda --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }
Write-Output "egitim bitti $(Get-Date -Format o)"

& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
	--output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }

& $py ml/artifacts/f850/er_score_path.py --cache $cache --selfplay ml/runs/f850/selfplay_big.json `
	--model "$dir/model.onnx" --paths policy,value --out "$run/er_paths_P13v_pilot.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER"; exit 1 }

Write-Output "=== F8-50.31 P13v pilot TAMAM $(Get-Date -Format o) ==="