# F8-50.33: recete cesitliligi topluluk kaldirac -- uc yeni uye.
#
# F8-50.32: topluluk 3 uyede doyuyor ve kazanc tohum cesitliliginden degil
# recete cesitliliginden geliyor (P12+P13v+P13s1 0,002677 vs
# P12+P13s1+P13s2 0,002885, fark -0,000208 anlamli). Cesitlilik kaynagi
# paylasilan govdenin farkli kayipla egitilmesi.
#
# Bu kosu uc modeli tek degiskenle farkli receteyle egitir (100000 adim):
#   P14a: --value-listwise-weight 2.0, tohum 1  (P13v recetesi, yeni tohum)
#   P14b: --policy-temperature 0.03, tohum 0
#   P14c: --dist-weight 1.0, tohum 0
# Sonra P12+P13v+her biri ve 5'li topluluk olculur; en iyi bilinen
# P12+P13v+P13s1 (0,002677) ile eslesmis bootstrap yapilir.
#
# GPU 19 surecle paylasimli (4 GB kart); egitim CUDA OOM ile dusebilir.
# Train-One 6 kez dener, aralarda 5 dk bekler.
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

$base = @(
	"--data", $data,
	"--profile", "large", "--symmetry", "--symmetry-mode", "higgins-value",
	"--steps", "100000", "--lr", "0.001", "--batch", "32",
	"--value-weight", "1.0", "--dist-weight", "2.0", "--policy-temperature", "0.05",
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

Write-Output "=== F8-50.33 recete cesitliligi basladi $(Get-Date -Format o) ==="
Train-One -Name "P14a_gammon" -Extra @("--value-listwise-weight", "2.0") -Seed 1
Train-One -Name "P14b_gammon" -Extra @("--policy-temperature", "0.03") -Seed 0
Train-One -Name "P14c_gammon" -Extra @("--dist-weight", "1.0") -Seed 0

$m12 = "$run/P12_gammon/model.onnx"
$m13v = "$run/P13v_pilot/model.onnx"
$m13s1 = "$run/P13s1_gammon/model.onnx"
$m14a = "$run/P14a_gammon/model.onnx"
$m14b = "$run/P14b_gammon/model.onnx"
$m14c = "$run/P14c_gammon/model.onnx"
foreach ($m in @($m12, $m13v, $m13s1, $m14a, $m14b, $m14c)) {
	if (-not (Test-Path $m)) { Write-Output "DURDURULDU: $m yok"; exit 1 }
}

$sets = @(
	@("ens3_14a", "$m12,$m13v,$m14a"),
	@("ens3_14b", "$m12,$m13v,$m14b"),
	@("ens3_14c", "$m12,$m13v,$m14c"),
	@("ens5", "$m12,$m13v,$m14a,$m14b,$m14c")
)
foreach ($s in $sets) {
	$tag = $s[0]; $models = $s[1]
	& $py ml/artifacts/f850/er_score_path.py --cache $cache --selfplay $sp `
		--model $models --paths ensemble --out "$run/er_paths_$tag.json" --quiet
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER $tag"; exit 1 }
	& $py ml/artifacts/f850/er_compare.py "$run/er_paths_$tag.json" ensemble `
		"$run/er_paths_ens3.json" ensemble --out "$run/er_compare_${tag}_vs_ens3.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma $tag"; exit 1 }
}

Write-Output "=== F8-50.33 recete cesitliligi TAMAM $(Get-Date -Format o) ==="
