# F8-50: korpusu duzeltilmis etiketleyiciyle yeniden etiketle (12 paralel shard).
#
# Kullanim:  powershell -ExecutionPolicy Bypass -File ml\artifacts\f850\run_relabel.ps1
param(
    [int]$Shards = 12,
    [int]$Plies = 2,
    [string]$Corpus = "ml\runs\f843\all_dagger3c.npz",
    [string]$OutDir = "ml\runs\f850\shards"
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
Set-Location $root
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = Join-Path $root "ml"
$python = "C:\Program Files\Python310\python.exe"

$jobs = @()
for ($i = 0; $i -lt $Shards; $i++) {
    $out = Join-Path $OutDir ("shard_{0:d2}.npz" -f $i)
    $json = Join-Path $OutDir ("shard_{0:d2}.json" -f $i)
    $log = Join-Path $OutDir ("shard_{0:d2}.log" -f $i)
    $argList = @(
        "ml\artifacts\f850\relabel.py",
        "--corpus", $Corpus,
        "--out", $out,
        "--json", $json,
        "--shards", "$Shards",
        "--shard-index", "$i",
        "--plies", "$Plies",
        "--quiet"
    )
    $jobs += Start-Process -FilePath $python -ArgumentList $argList `
        -RedirectStandardOutput $log -RedirectStandardError ($log + ".err") `
        -NoNewWindow -PassThru
}

Write-Host ("{0} shard baslatildi (plies={1})" -f $Shards, $Plies)
$jobs | Wait-Process
Write-Host "tum shard'lar bitti"
Get-ChildItem $OutDir -Filter "shard_*.json" | ForEach-Object {
    $j = Get-Content $_.FullName -Raw | ConvertFrom-Json
    "{0}: labeled={1} skipped={2} cands={3} masked={4} s/pos={5}" -f `
        $_.Name, $j.labeled, $j.skipped, $j.candidates, $j.maskedCandidateRate, $j.secondsPerPosition
}