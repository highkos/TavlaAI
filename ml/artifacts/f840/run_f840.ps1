# F8-40: DAgger -- kendi dagitimimizdan gelen pozisyonlarla yeniden egitim
#
# F8-39 teshisi: degerlendirme korpusu gnubg 2-ply kendi kendine oyundan
# geliyor (sourceCounts.self = 0). Modelimiz ~0-ply gucunde oynadigi icin
# kendi oyununda ulastigi pozisyonlar korpustakilerden neredeyse tamamen
# ayrilabiliyor (AUC 0,9904) ve orada hatasi 1,9-2,4 kat buyuk. Kontrol:
# gnubg 0-ply bizim pozisyonlarimizda 0,002452, kendi korpusunda 0,005568
# -- yani pozisyonlar daha kolay, sorun ortakdegisken kaymasi.
#
# Cozum (DAgger): N'nin kendi ziyaret ettigi 20k pozisyonu gnubg 2-ply ile
# etiketle ve egitim kumesine karistir. Tek degisken: veri kumesi.
# Tarif N ile ayni (large, higgins-value, cand, lw=0.5, dw=2.0).
#
# Kapilar:
#   1. gnubg korpusu ER <= 0,0065 (gerileme yok)
#   2. taze self-play contact ER < 0,010 (0,0165-0,0201'den)
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f840"
$shards = 8

Write-Output "=== F8-40 basladi $(Get-Date -Format o) ==="

# --- 1. Etiketleme (8 paralel dilim) ---
$procs = @()
for ($i = 0; $i -lt $shards; $i++) {
    $log = "$run/label_$i.log"
    $err = "$run/label_$i.err"
    $args = @(
        "ml/gnubg_distill.py", "label-policy",
        "--positions-file", "$run/dagger_positions.json",
        "--shards", "$shards", "--shard-index", "$i",
        "--plies", "2", "--dists",
        "--out", "$run/dagger_shard_$i.npz", "--quiet"
    )
    $procs += Start-Process -FilePath $py -ArgumentList $args -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$log" -RedirectStandardError "$root/$err"
}
Write-Output "etiketleme: $shards dilim basladi, PID $($procs.Id -join ',')"
$procs | Wait-Process
Write-Output "etiketleme bitti $(Get-Date -Format o)"
$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
    if (-not (Test-Path "$run/dagger_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

# --- 2. Dilimleri birlestir ---
$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/dagger_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger.npz" --json "$run/dagger_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

# --- 3. Egitim kumesiyle birlestir ---
& $py ml/gnubg_distill.py merge-policy --shard "ml/runs/f820/split/all.npz" --shard "$run/dagger.npz" `
    --out "$run/all_dagger.npz" --json "$run/all_dagger_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

# --- 4. Egitim (N tarifi, tek degisken: veri) ---
$dir = "$run/P_dagger"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $py ml/phase_experts.py train `
    --data "$run/all_dagger.npz" --out-dir $dir `
    --profile large --symmetry --symmetry-mode higgins-value --steps 40000 --lr 0.001 --batch 32 `
    --value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.1 `
    --value-target cand --value-listwise-weight 0.5 `
    --value-listwise-temperature 0.05 `
    --val-fraction 0.1 --patience 0 --eval-every 500 `
    --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
    --seed 0 --device cuda
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }

# --- 5. ONNX ---
& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
    --output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }

# --- 6. gnubg korpusu ER (kapi 1) ---
& $py ml/value_diag.py --model "$dir/model.onnx" `
    --corpus ml/artifacts/reference_corpus_v3.json --split all `
    --cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case `
    --out "$dir/value_diag.json" --md "$dir/value_diag.md"

# --- 7. Taze self-play seti (egitimde kullanilmayan tohum) ---
& $py ml/runs/f839/selfplay_shift.py gen --model "$dir/model.onnx" --games 60 --seed 20261212 `
    --out "$run/selfplay_P.json"
& $py ml/runs/f839/selfplay_shift.py gen --model ml/artifacts/f838/champion_N.onnx --games 60 --seed 20261212 `
    --out "$run/selfplay_eval.json"

# --- 8. Taze sette ER (kapi 2) ---
& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay "$run/selfplay_eval.json" `
    --limit 250 --plies 2 --seed 4242 --out "$run/er_P.json"
& $py ml/runs/f839/selfplay_shift.py er --model ml/artifacts/f838/champion_N.onnx --selfplay "$run/selfplay_eval.json" `
    --limit 250 --plies 2 --seed 4242 --out "$run/er_N_eval.json"

# --- 9. Kontrol: gnubg 0-ply ayni sette ---
& $py ml/runs/f839/gnubg_control.py --selfplay "$run/selfplay_eval.json" --model "$dir/model.onnx" `
    --limit 250 --out "$run/control_P.json"

Write-Output "=== F8-40 TAMAM $(Get-Date -Format o) ==="