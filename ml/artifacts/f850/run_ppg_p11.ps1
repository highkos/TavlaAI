# F8-50.27: P11 ppg -- ER'deki -%24'luk kazanc oyuna yansiyor mu?
#
# F8-50.26: toplulugun ER kazanci (-0,000468) ppg'de gorunmedi (-0,0080
# [-0,1090; +0,0910], anlamsiz). P11'in ER kazanci onun iki kati
# (-0,000966, P8'e karsi anlamli). Bu kosu P11'i P8 kontroluyle ayni zar
# tohumuyla (2026) 2000'er oyun oynatir. Denetim noktasinda her satir bir
# **cift**tir (ayni zar iki renk = 2 oyun), yani 2000 oyun = 1000 satir;
# P8 denetim noktasi da 1000 satirdir ve eslesmis karsilastirma ayni
# sayida cift ister. f823_ppg_compare.py eslesmis fark ve GA verir.
#
# Not: eslesmis farkin SE'si ~0,05 oldugu icin test ancak ~0,14 ppg'lik
# bir farki %80 gucle cozer. Sonuc "yok" ise bu "kazanmiyor" demek degil,
# "bu buyukluk olculemedi" demektir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$workers = 6

$m11 = "$run/P11_gammon/model.onnx"
if (-not (Test-Path $m11)) { Write-Output "DURDURULDU: $m11 yok"; exit 1 }
if (-not (Test-Path "$run/ppg_P8_2ply.jsonl")) {
	Write-Output "DURDURULDU: $run/ppg_P8_2ply.jsonl yok -- once run_ppg_p10.ps1"
	exit 1
}

Write-Output "=== F8-50.27 P11 ppg basladi $(Get-Date -Format o) ==="
$a = @(
	"ml/vs_gnubg.py",
	"--model", $m11,
	"--games", "2000", "--path", "policy",
	"--gnubg-plies", "2", "--seed", "2026", "--workers", "$workers",
	"--checkpoint", "$run/ppg_P11_2ply.jsonl",
	"--out", "$run/ppg_P11_2ply.json",
	"--markdown", "$run/ppg_P11_2ply.md",
	"--quiet"
)
$p = Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
	-RedirectStandardOutput "$root/$run/ppg_P11_2ply.log" -RedirectStandardError "$root/$run/ppg_P11_2ply.err"
Write-Output "ppg: PID $($p.Id)"
$p | Wait-Process
Write-Output "ppg bitti $(Get-Date -Format o)"

if (-not (Test-Path "$run/ppg_P11_2ply.jsonl")) {
	Write-Output "DURDURULDU: P11 kosusu cikti uretmedi"
	Get-Content "$root/$run/ppg_P11_2ply.err" -Tail 20
	exit 1
}

& $py ml/f823_ppg_compare.py --control "$run/ppg_P8_2ply.jsonl" --treatment "$run/ppg_P11_2ply.jsonl" `
	--out "$run/ppg_compare_P11.json" --md "$run/ppg_compare_P11.md"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma"; exit 1 }

Write-Output "=== F8-50.27 P11 ppg TAMAM $(Get-Date -Format o) ==="