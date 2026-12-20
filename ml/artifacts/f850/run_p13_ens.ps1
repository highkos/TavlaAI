# F8-50.32: esit gucte modellerin toplulugu.
#
# F8-50.31: politika kafasi 100000 adimda doyuyor (0,002963 vs P12 500K
# 0,002974) ve esit gucte iki modelin ortalama logiti 0,002837 veriyor
# (anlamsiz ama yon dogru). Bu surucu iki model daha egitir (tohum 1, 2;
# 100000 adim; standart recete) ve P12 + P13v + P13a + P13b toplulugunu olcer.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$data = "$run/all_dagger6.npz"
$cache = "$run/er_ref_8505.json"
$sp = "$run/selfplay_big.json"

if (-not (Test-Path $data)) { Write-Output "DURDURULDU: $data yok"; exit 1 }

Write-Output "=== F8-50.32 topluluk basladi $(Get-Date -Format o) ==="

foreach ($seed in 1, 2) {
	$tag = "P13s$seed"
	$dir = "$run/${tag}_gammon"
	New-Item -ItemType Directory -Force -Path $dir | Out-Null
	Write-Output "--- $tag (tohum $seed) basladi $(Get-Date -Format o) ---"
	& $py ml/phase_experts.py train `
		--data $data --out-dir $dir `
		--profile large --symmetry --symmetry-mode higgins-value --steps 100000 --lr 0.001 --batch 32 `
		--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
		--value-target cand --value-listwise-weight 0.5 `
		--value-listwise-temperature 0.05 `
		--val-fraction 0.1 --patience 0 --eval-every 1000 `
		--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
		--seed $seed --device cuda --quiet
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $tag egitim"; exit 1 }
	& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
		--output-version 2 --profile large
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $tag ihracat"; exit 1 }
	Write-Output "--- $tag bitti $(Get-Date -Format o) ---"
}

$models = "$run/P12_gammon/model.onnx,$run/P13v_pilot/model.onnx,$run/P13s1_gammon/model.onnx,$run/P13s2_gammon/model.onnx"
& $py ml/artifacts/f850/er_score_path.py --cache $cache --selfplay $sp `
	--model $models --paths policy,ensemble --out "$run/er_paths_ens4.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: topluluk ER"; exit 1 }

& $py ml/artifacts/f850/er_compare.py "$run/er_paths_ens4.json" ensemble `
	"$run/er_paths_ens4.json" policy --out "$run/er_compare_ens4.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: topluluk bootstrap"; exit 1 }

Write-Output "=== F8-50.32 topluluk TAMAM $(Get-Date -Format o) ==="