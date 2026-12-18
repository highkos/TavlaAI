# F8-50.24: topluluk (P8+P9+P10) ppg -- ER'deki anlamli kazanc oyuna yansiyor mu?
#
# F8-50.17/50.22: farkli tohumlarla egitilmis aglarin ortalama logit'i tek
# agdan anlamli derecede iyi ER veriyor (P8+P9 -0,000268; P10+P8+P9
# -0,000468). Bu, olculen tek anlamli kazanc. Ama toplulugun **ppg'si hic
# olculmedi**. Bu kosu P8 kolunu (zaten var) ve toplulugu ayni zar tohumuyla
# (2026) 2000'er oyun oynatir. Denetim noktasinda her satir bir **cift**tir
# (ayni zar iki renk = 2 oyun), yani 2000 oyun = 1000 satir; P8 denetim
# noktasi da 1000 satirdir ve eslesmis karsilastirma ayni sayida cift ister.
# f823_ppg_compare.py eslesmis fark ve GA verir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$workers = 6

$m8 = "$run/P8_gammon/model.onnx"
$m9 = "$run/P9_gammon/model.onnx"
$m10 = "$run/P10_gammon/model.onnx"
foreach ($m in @($m8, $m9, $m10)) {
	if (-not (Test-Path $m)) { Write-Output "DURDURULDU: $m yok"; exit 1 }
}
if (-not (Test-Path "$run/ppg_P8_2ply.jsonl")) {
	Write-Output "DURDURULDU: $run/ppg_P8_2ply.jsonl yok -- once run_ppg_p10.ps1"
	exit 1
}

Write-Output "=== F8-50.24 topluluk ppg basladi $(Get-Date -Format o) ==="
$a = @(
	"ml/vs_gnubg.py",
	"--model", $m8,
	"--ensemble", $m9, $m10,
	"--games", "2000", "--path", "ensemble",
	"--gnubg-plies", "2", "--seed", "2026", "--workers", "$workers",
	"--checkpoint", "$run/ppg_ENS_2ply.jsonl",
	"--out", "$run/ppg_ENS_2ply.json",
	"--markdown", "$run/ppg_ENS_2ply.md",
	"--quiet"
)
$p = Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
	-RedirectStandardOutput "$root/$run/ppg_ENS_2ply.log" -RedirectStandardError "$root/$run/ppg_ENS_2ply.err"
Write-Output "ppg: PID $($p.Id)"
$p | Wait-Process
Write-Output "ppg bitti $(Get-Date -Format o)"

if (-not (Test-Path "$run/ppg_ENS_2ply.jsonl")) {
	Write-Output "DURDURULDU: topluluk kosusu cikti uretmedi"
	Get-Content "$root/$run/ppg_ENS_2ply.err" -Tail 20
	exit 1
}

& $py ml/f823_ppg_compare.py --control "$run/ppg_P8_2ply.jsonl" --treatment "$run/ppg_ENS_2ply.jsonl" `
	--out "$run/ppg_compare_ENS.json" --md "$run/ppg_compare_ENS.md"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma"; exit 1 }

Write-Output "=== F8-50.24 topluluk ppg TAMAM $(Get-Date -Format o) ==="