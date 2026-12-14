# F8-50.9: ikili siralama (pairwise ranking) terimi -- hic denenmedi.
#
# Neden simdi: F8-50.7 iki hipotezi curuttu (aday kumesi tavan degil; ppg
# acigi ayri bir mekanizma degil, sadece ER x 28,1). Geriye kalan en buyuk
# yapisal acik su: egitim hedefi **yumusak KL** (T=0,05), ama ER **argmax
# dogrulugu**. Yumusak KL, yakin esitliklerde yanlis siralama yapsa bile
# kucuk ceza alir; yani olculen metrigi dogrudan optimize eden bir terim yok.
#
# `--rank-weight` kodu zaten vardi ama **olu koddu**: terim ayri `rank_head`e
# uygulaniyordu ve `export_onnx.py` o kafayi atiyor ("Siralama kafasi yalnizca
# egitimde kullanilir"). Yani hicbir recete onu kullanmadi ve kullansa da
# ONNX argmax'ini degistiremezdi. F8-50.9 once bunu duzeltti: varsayilan
# `--rank-target policy` terimi **ihrac edilen policy_logit** uzerine uygular.
#
# Tek degisken: --rank-weight. Recete P8 ile ayni (T=0,05), 60 bin adim.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/rank"
$v2m = "ml/runs/f850/all_dagger3c_v2m.npz"
$eval = "ml/runs/f840/selfplay_eval.json"

$arms = @(
	@{ name = "rw0"; rw = 0.0 },
	@{ name = "rw05"; rw = 0.5 },
	@{ name = "rw1"; rw = 1.0 },
	@{ name = "rw2"; rw = 2.0 }
)

Write-Output "=== F8-50.9 basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
	$dir = "$run/$($a.name)"
	New-Item -ItemType Directory -Force -Path $dir | Out-Null
	Write-Output "--- $($a.name) (rank_weight=$($a.rw)) basladi $(Get-Date -Format o)"
	& $py ml/phase_experts.py train `
		--data $v2m --out-dir $dir `
		--profile large --symmetry --symmetry-mode higgins-value --steps 60000 --lr 0.001 --batch 32 `
		--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
		--value-target cand --value-listwise-weight 0.5 `
		--value-listwise-temperature 0.05 `
		--rank-weight $a.rw --rank-target policy `
		--val-fraction 0.1 --patience 0 --eval-every 1000 `
		--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
		--seed 0 --device cuda --quiet
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.name)"; exit 1 }
	& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
		--output-version 2 --profile large
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat $($a.name)"; exit 1 }
	& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay $eval `
		--limit 1000 --plies 2 --seed 4242 --out "$run/er_$($a.name)_1000.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER $($a.name)"; exit 1 }
	Write-Output "--- $($a.name) bitti $(Get-Date -Format o)"
}
Write-Output "=== F8-50.9 TAMAM $(Get-Date -Format o) ==="
