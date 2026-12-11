# F8-41: DAgger tur 2 -- P'nin kendi dagitimindan 20k pozisyon
#
# F8-40 tek turda contact ER'sini %38 dusurdu (0,012388 -> 0,007595) ama
# gnubg 0-ply'ye karsi oran 2,63x -> 1,82x'te kaldi. Standart uygulama
# 2-3 turdur: model degisince ziyaret ettigi pozisyonlar da degisir.
#
# Bu tur P'nin (F8-40 modeli) dagitimindan toplar. Tek degisken yine
# veri kumesi; tarif N/P ile ayni.
#
# Olcum seti degismez: selfplay_eval.json (tohum 20261212, N tarafindan
# uretildi) -- boylece N / P / P2 uc yonlu karsilastirilabilir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f841"
$shards = 8
New-Item -ItemType Directory -Force -Path $run | Out-Null

Write-Output "=== F8-41 tur 2 basladi $(Get-Date -Format o) ==="

# --- 1. Toplama (P'nin dagitimi) ---
& $py ml/runs/f840/dagger.py gen --model "ml/runs/f840/P_dagger/model.onnx" `
    --games 1200 --seed 20261213 --positions 20000 `
    --out "$run/dagger2_positions.json" --stats "$run/dagger2_stats.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: toplama"; exit 1 }

# --- 2. Etiketleme (8 paralel dilim) ---
$procs = @()
for ($i = 0; $i -lt $shards; $i++) {
    $a = @(
        "ml/gnubg_distill.py", "label-policy",
        "--positions-file", "$run/dagger2_positions.json",
        "--shards", $shards, "--shard-index", "$i",
        "--plies", "2", "--dists",
        "--out", "$run/dagger2_shard_$i.npz", "--quiet"
    )
    $procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$run/label_$i.log" -RedirectStandardError "$root/$run/label_$i.err"
}
Write-Output "etiketleme: $shards dilim, PID $($procs.Id -join ',')"
$procs | Wait-Process
Write-Output "etiketleme bitti $(Get-Date -Format o)"
$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
    if (-not (Test-Path "$run/dagger2_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

# --- 3. Dilimleri birlestir ---
$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/dagger2_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger2.npz" --json "$run/dagger2_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

# --- 4. Tur 1 korpusuyla birlestir ---
& $py ml/gnubg_distill.py merge-policy --shard "ml/runs/f840/all_dagger.npz" --shard "$run/dagger2.npz" `
    --out "$run/all_dagger2.npz" --json "$run/all_dagger2_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== F8-41 asama A TAMAM $(Get-Date -Format o) ==="