# F8-50.34: topluluk damitma (ensemble distillation) -- ens6 -> tek model.
#
# F8-50.33: topluluk 3-6 uyede doydu; en iyi olcum ens6 (P12+P13v+P13s1+
# P14a+P14b+P14c) 0,002623, tek model P12 0,002974. Topluluk kazanci
# cikarim maliyetini 6 katina cikariyor. Soru: toplulugun bilgisi **tek**
# modele sigar mi?
#
# Yontem: `teacher_logits.py` ens6'nin ortalama policy_logit'ini korpusun
# tum adaylari icin hesapladi (12953584 aday, 578118 pozisyon);
# `make_distill_corpus.py` bunu `cand_3t` sutununa yazdi (olcek 1,0).
# Egitim `--policy-temperature 1.0` ile cagrilir: hedef
# `softmax(ogretmen_logit)` olur. Sicaklik kalibrasyonu
# (`distill_calib2.json`): ogretmen T=1 entropi 1,3218; gnubg hedefi
# T=0,05 entropi 1,2470 -- yakin. `cand_equity` (deger kafasi) ve `dist`
# (6 sinifli dagilim) degismedi.
#
# Iki kol, tek degisken `--warm-start`:
#   P15a: sifirdan, tohum 0
#   P15b: P12'den warm-start, tohum 0
# Recetenin geri kalani P12/P14 ile birebir ayni (100000 adim).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$data = "$run/all_dagger6_ens6.npz"
$cache = "$run/er_ref_8505.json"
$sp = "$run/selfplay_big.json"

if (-not (Test-Path $data)) { Write-Output "DURDURULDU: $data yok"; exit 1 }

$base = @(
	"--data", $data,
	"--profile", "large", "--symmetry", "--symmetry-mode", "higgins-value",
	"--steps", "100000", "--lr", "0.001", "--batch", "32",
	"--value-weight", "1.0", "--dist-weight", "2.0", "--policy-temperature", "1.0",
	"--value-target", "cand", "--value-listwise-weight", "0.5",
	"--value-listwise-temperature", "0.05",
	"--val-fraction", "0.1", "--patience", "0", "--eval-every", "1000",
	"--weight-decay", "0.0001", "--lr-schedule", "cosine", "--lr-final-ratio", "0.1",
	"--device", "cuda", "--quiet"
)

function Train-One {
	param([string]$Name, [string[]]$Extra, [int]$Seed)
	$dir = "$run/$Name"
	New-Item -ItemType Directory -Force -Path $dir | Out-Null
	$ok = $false
	for ($try = 1; $try -le 6; $try++) {
		Write-Output "--- $Name (tohum $Seed) deneme $try basladi $(Get-Date -Format o) ---"
		$args2 = $base + $Extra + @("--out-dir", $dir, "--seed", "$Seed")
		& $py ml/phase_experts.py train @args2
		if ($LASTEXITCODE -eq 0) { $ok = $true; break }
		Write-Output "--- $Name deneme $try basarisiz (kod $LASTEXITCODE), 5 dk bekle ---"
		Start-Sleep -Seconds 300
	}
	if (-not $ok) { Write-Output "DURDURULDU: $Name egitim 6 denemede basarisiz"; exit 1 }
	& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
		--output-version 2 --profile large
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $Name ihracat"; exit 1 }
	Write-Output "--- $Name bitti $(Get-Date -Format o) ---"
}

Write-Output "=== F8-50.34 topluluk damitma basladi $(Get-Date -Format o) ==="
Train-One -Name "P15a_gammon" -Extra @() -Seed 0
Train-One -Name "P15b_gammon" -Extra @("--warm-start", "$run/P12_gammon/checkpoint.pt") -Seed 0

foreach ($tag in @("P15a", "P15b")) {
	$m = "$run/${tag}_gammon/model.onnx"
	if (-not (Test-Path $m)) { Write-Output "DURDURULDU: $m yok"; exit 1 }
	& $py ml/artifacts/f850/er_score_path.py --cache $cache --selfplay $sp `
		--model $m --paths policy --out "$run/er_paths_$tag.json" --quiet
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER $tag"; exit 1 }
	& $py ml/artifacts/f850/er_compare.py "$run/er_paths_$tag.json" policy `
		"$run/er_paths_ens3.json" policy --out "$run/er_compare_${tag}_vs_P12.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma $tag vs P12"; exit 1 }
	& $py ml/artifacts/f850/er_compare.py "$run/er_paths_$tag.json" policy `
		"$run/er_paths_ens6.json" ensemble --out "$run/er_compare_${tag}_vs_ens6.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma $tag vs ens6"; exit 1 }
}

Write-Output "=== F8-50.34 topluluk damitma TAMAM $(Get-Date -Format o) ==="