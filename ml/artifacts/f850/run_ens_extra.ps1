# F8-50.33 ek: mevcut denetim noktalariyla ek topluluk alt kumeleri (egitim yok).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$cache = "$run/er_ref_8505.json"
$sp = "$run/selfplay_big.json"

$m10 = "$run/P10_gammon/model.onnx"
$m11 = "$run/P11_gammon/model.onnx"
$m12 = "$run/P12_gammon/model.onnx"
$m13v = "$run/P13v_pilot/model.onnx"
$m13s1 = "$run/P13s1_gammon/model.onnx"
$m14a = "$run/P14a_gammon/model.onnx"
$m14b = "$run/P14b_gammon/model.onnx"
$m14c = "$run/P14c_gammon/model.onnx"
foreach ($m in @($m10,$m11,$m12,$m13v,$m13s1,$m14a,$m14b,$m14c)) {
	if (-not (Test-Path $m)) { Write-Output "DURDURULDU: $m yok"; exit 1 }
}

$sets = @(
	@("ens4_11", "$m11,$m12,$m13v,$m13s1"),
	@("ens4_10", "$m10,$m12,$m13v,$m13s1"),
	@("ens4_14a", "$m12,$m13v,$m13s1,$m14a"),
	@("ens4_14b", "$m12,$m13v,$m13s1,$m14b"),
	@("ens5_ab", "$m12,$m13v,$m13s1,$m14a,$m14b"),
	@("ens6", "$m12,$m13v,$m13s1,$m14a,$m14b,$m14c")
)
foreach ($s in $sets) {
	$tag = $s[0]; $models = $s[1]
	Write-Output "--- $tag $(Get-Date -Format o) ---"
	& $py ml/artifacts/f850/er_score_path.py --cache $cache --selfplay $sp `
		--model $models --paths ensemble --out "$run/er_paths_$tag.json" --quiet
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER $tag"; exit 1 }
	& $py ml/artifacts/f850/er_compare.py "$run/er_paths_$tag.json" ensemble `
		"$run/er_paths_ens3.json" ensemble --out "$run/er_compare_${tag}_vs_ens3.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma $tag"; exit 1 }
}
Write-Output "=== ek alt kumeler TAMAM $(Get-Date -Format o) ==="