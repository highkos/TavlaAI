# F8-49.1: 2-ply vs 3-ply etiket tanilamasi.
#
# Soru: 3-ply etiketler P4'un sahip OLMADIGI bilgi tasiyor mu? Tasimiyorsa
# 164K pozisyonu 3-ply ile yeniden etiketlemek (olculen 5.08 s/pozisyon ile
# ~232 saat) bosa gider.
#
# Yontem: AYNI 1000 pozisyon (seed 9000, max_plies 40 -- korpusla ayni uretim
# protokolu) iki derinlikte etiketlenir. Karsilastirma:
#   * en iyi hamle uyusma orani
#   * 2-ply'in secimi 3-ply altinda ne kadar equity kaybediyor
#   * P4'un iki etiket kumesine karsi ER'si (ayni pozisyonlar)
#
# Ucuncu madde belirleyici: ER(3-ply) >> ER(2-ply) ise etiketlerde modelin
# gormedigi bilgi var -> yeniden etiketleme anlamli. Esitse tavan zaten
# ulasilmis -> egitime yatirim yapilmali.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f849"
$pos = "$run/diag_positions.json"
$shards = 12

function Label($tag, $plies, $extra) {
	$t0 = Get-Date
	$procs = @()
	for ($k = 0; $k -lt $shards; $k++) {
		$a = @("ml/gnubg_distill.py", "label-policy",
			   "--out", "$run/diag_${tag}_$k.npz",
			   "--positions-file", $pos,
			   "--shards", "$shards", "--shard-index", "$k",
			   "--plies", "$plies", "--quiet") + $extra
		$procs += Start-Process -FilePath $py -ArgumentList $a -PassThru -NoNewWindow `
			-RedirectStandardOutput "$run/diag_${tag}_$k.log" `
			-RedirectStandardError "$run/diag_${tag}_$k.err"
	}
	$procs | Wait-Process
	$t1 = Get-Date
	$sec = [math]::Round(($t1 - $t0).TotalSeconds, 1)
	Write-Output "etiketleme $tag bitti: $sec s ($([math]::Round($sec / 1000, 2)) s/pozisyon)"
	$shardArgs = @()
	for ($k = 0; $k -lt $shards; $k++) { $shardArgs += @("--shard", "$run/diag_${tag}_$k.npz") }
	& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/diag_$tag.npz" --json "$run/diag_${tag}_merge.json"
	Write-Output "birlestirme $tag cikis=$LASTEXITCODE"
}

Write-Output "=== F8-49.1 basladi $(Get-Date -Format o) ==="
Label "2ply" 2 @()
Label "3ply" 3 @("--dist-plies", "2")
Write-Output "=== F8-49.1 TAMAM $(Get-Date -Format o) ==="
