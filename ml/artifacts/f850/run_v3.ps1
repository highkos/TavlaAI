# F8-50.13: aday maskesi kaldirilmis korpus (v3) -- P8 ile temiz A/B.
#
# Neden: korpusta `cand_equity`'nin %64,04'u NaN (F8-50.12). Deger ve listwise
# kayiplari bu adaylar icin gradyan uretmiyor; ER ise argmax'i **tum** adaylar
# uzerinden aliyor. Yani model, siralanmasi gereken adaylarin cogu icin hicbir
# sinyal gormuyor.
#
# Maske etiketleyicinin dogal siniri degil: `relabel.py` tum adaylari
# `eval_afterstates(boards, -1, dists=False)` ile etiketliyor ve duman testinde
# `maskedCandidateRate = 0,0` veriyor. v2m korpusu bilerek "v2 etiket + v1 aday
# maskesi" olarak birlesitirilmisti.
#
# Recete P8 ile **birebir** ayni (T=0,05, large, 500000 adim, ayni deger
# terimleri). Tek degisken korpus. Boylece fark yalnizca maskeye atfedilebilir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$v3 = "$run/all_dagger3c_v3.npz"
$eval = "ml/runs/f840/selfplay_eval.json"
$dir = "$run/P9_gammon"

if (-not (Test-Path $v3)) {
	Write-Output "DURDURULDU: $v3 yok -- once merge.py"
	exit 1
}

Write-Output "=== F8-50.13 basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null

& $py ml/phase_experts.py train `
	--data $v3 --out-dir $dir `
	--profile large --symmetry --symmetry-mode higgins-value --steps 500000 --lr 0.001 --batch 32 `
	--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
	--value-target cand --value-listwise-weight 0.5 `
	--value-listwise-temperature 0.05 `
	--val-fraction 0.1 --patience 0 --eval-every 1000 `
	--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
	--seed 0 --device cuda --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }
Write-Output "egitim bitti $(Get-Date -Format o)"

& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
	--output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }

# P8 ile ayni harness, ayni vaka kumesi, ayni seed.
& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay $eval `
	--limit 1000 --plies 2 --seed 4242 --out "$run/er_P9_1000.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER"; exit 1 }

& $py ml/artifacts/f850/paired_er.py "$run/er_P9_1000.json" "$run/er_P8_1000.json" `
	--out "$run/paired_P9_P8.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: esli bootstrap"; exit 1 }

& $py ml/artifacts/f850/decompose.py --corpus $v3 --limit 1500 --seed 11 `
	--model "P9=$dir/checkpoint.pt" --model "P8=$run/P8_gammon/checkpoint.pt" `
	--out "$run/decompose_P9.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: decompose"; exit 1 }

& $py ml/artifacts/f850/sharpness.py --corpus $v3 `
	--model "P9=$dir/checkpoint.pt" --model "P8=$run/P8_gammon/checkpoint.pt" `
	--limit 1500 --seed 11 --out "$run/sharpness_P9.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: sharpness"; exit 1 }

& $py ml/artifacts/f849/insample_er.py --corpus $v3 --limit 2000 --seed 7 `
	--models "$dir/model.onnx" "$run/P8_gammon/model.onnx" `
	--out "$run/insample_er_P9.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: in-sample ER"; exit 1 }

Write-Output "=== F8-50.13 TAMAM $(Get-Date -Format o) ==="
