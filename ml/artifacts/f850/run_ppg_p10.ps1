# F8-50.22: P8 vs P10 eslesmis ppg (gnubg 2-ply, ayni zar tohumu).
#
# 103.64.2: ER %24 dustu ama ppg oynamadi; eslesmemis kollar +-0,06 GA ile
# 0,02'lik farki bile goremez. Bu kosu iki kolu ayni zar tohumuyla (2026)
# oynatir ve --checkpoint JSONL yazdirir; f823_ppg_compare.py eslesmis fark
# icin GA verir (F8-41'de standart hata 0,065).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$workers = 6

$arms = @(
    @{ tag = "P8";  model = "$run/P8_gammon/model.onnx" },
    @{ tag = "P10"; model = "$run/P10_gammon/model.onnx" }
)
foreach ($a in $arms) {
    if (-not (Test-Path $a.model)) { Write-Output "DURDURULDU: $($a.model) yok"; exit 1 }
}

Write-Output "=== F8-50.22 ppg basladi $(Get-Date -Format o) ==="
$procs = @()
foreach ($a in $arms) {
    $args = @(
        "ml/vs_gnubg.py",
        "--model", $a.model,
        "--games", "2000", "--path", "policy",
        "--gnubg-plies", "2", "--seed", "2026", "--workers", "$workers",
        "--checkpoint", "$run/ppg_$($a.tag)_2ply.jsonl",
        "--out", "$run/ppg_$($a.tag)_2ply.json",
        "--markdown", "$run/ppg_$($a.tag)_2ply.md",
        "--quiet"
    )
    $procs += Start-Process -FilePath $py -ArgumentList $args -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$run/ppg_$($a.tag)_2ply.log" -RedirectStandardError "$root/$run/ppg_$($a.tag)_2ply.err"
}
Write-Output "ppg: PID $($procs.Id -join ',')"
$procs | Wait-Process
Write-Output "ppg bitti $(Get-Date -Format o)"

& $py ml/f823_ppg_compare.py --control "$run/ppg_P8_2ply.jsonl" --treatment "$run/ppg_P10_2ply.jsonl" `
    --out "$run/ppg_compare_P10.json" --md "$run/ppg_compare_P10.md"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: karsilastirma"; exit 1 }

Write-Output "=== F8-50.22 ppg TAMAM $(Get-Date -Format o) ==="