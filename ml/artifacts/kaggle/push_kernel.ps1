# F8-50.42 -- Kaggle egitim kernelini gonder ve (istege bagli) bekle.
#
# On kosul: `kaggle` CLI kurulu ve `~/.kaggle/kaggle.json` yerinde
# (KAGGLE.md §1). Veri seti bir kez yuklenmis olmali (build_dataset.ps1).
#
# Kullanim:
#   powershell -NoProfile -ExecutionPolicy Bypass -File ml\artifacts\kaggle\push_kernel.ps1 `
#       -User KAGGLECI_KULLANICI_ADI -Out P18_gammon -Steps 500000 -Seeds 0,1 -Wait -Download
param(
	[Parameter(Mandatory = $true)][string]$User,
	[string]$Slug = "tavlaai-train",
	[string]$Dataset = "tavlaai-code",
	[string]$Data = "all_dagger7.npz",
	[string]$Out = "P18_gammon",
	[string]$Profile = "large",
	[int]$Steps = 500000,
	[string]$Seeds = "0",
	[string]$SymmetryMode = "higgins-value",
	[ValidateSet("gpu", "cpu")][string]$Accelerator = "gpu",
	[string]$Kaggle = "kaggle",
	[switch]$Wait,
	[switch]$Download
)
$ErrorActionPreference = "Continue"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
Set-Location $root

$template = Join-Path $PSScriptRoot "train_kernel.py"
if (-not (Test-Path $template)) { Write-Output "DURDURULDU: $template yok"; exit 1 }

$seedList = @($Seeds -split "[,\s]+" | Where-Object { $_ -ne "" } | ForEach-Object { [int]$_ })
if ($seedList.Count -eq 0) { Write-Output "DURDURULDU: tohum listesi bos"; exit 1 }

$kernelDir = "ml/runs/kaggle/kernel"
New-Item -ItemType Directory -Force -Path $kernelDir | Out-Null

# 1) CONFIG blogunu bu kosunun degerleriyle degistir
$cfg = [ordered]@{
	dataset                     = $Dataset
	data                        = $Data
	out                         = $Out
	profile                     = $Profile
	steps                       = $Steps
	seeds                       = $seedList
	lr                          = 0.001
	batch                       = 32
	value_weight                = 1.0
	dist_weight                 = 2.0
	policy_temperature          = 0.05
	value_listwise_weight       = 0.5
	value_listwise_temperature  = 0.05
	weight_decay                = 0.0001
	lr_final_ratio              = 0.1
	val_fraction                = 0.1
	eval_every                  = 1000
	checkpoint_every            = 5000
	symmetry_mode               = $SymmetryMode
	device                      = $(if ($Accelerator -eq "cpu") { "cpu" } else { "cuda" })
	preflight                   = $true
}
$configJson = $cfg | ConvertTo-Json -Depth 5
# ConvertTo-Json `true`/`false`/`null` uretir; Python `True`/`False`/`None` ister.
$configJson = $configJson -replace ":\s*true\b", ": True" -replace ":\s*false\b", ": False" -replace ":\s*null\b", ": None"
$block = "# --- push_kernel.ps1 bu blogu kendi degerleriyle degistirir -------------`nCONFIG = $configJson`n# ------------------------------------------------------------------------"

$source = [IO.File]::ReadAllText($template)
$pattern = "(?s)# --- push_kernel\.ps1.*?# -{10,}"
if ($source -notmatch $pattern) { Write-Output "DURDURULDU: CONFIG blogu bulunamadi"; exit 1 }
$source = $source -replace $pattern, $block
[IO.File]::WriteAllText((Join-Path $root "$kernelDir/train_kernel.py"), $source, (New-Object System.Text.UTF8Encoding($false)))

# 2) kernel ust verisi
$meta = [ordered]@{
	id                 = "$User/$Slug"
	title              = "TavlaAI " + ($Slug -replace "^tavlaai-", "" -replace "-", " ")
	code_file          = "train_kernel.py"
	language           = "python"
	kernel_type        = "script"
	is_private         = $true
	enable_gpu         = ($Accelerator -eq "gpu")
	enable_tpu         = $false
	enable_internet    = $false
	dataset_sources    = @("$User/$Dataset")
	competition_sources = @()
	kernel_sources     = @()
}
$metaJson = $meta | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText((Join-Path $root "$kernelDir/kernel-metadata.json"), $metaJson, (New-Object System.Text.UTF8Encoding($false)))

Write-Output "kernel paketi: $kernelDir ($Out, $Profile, $Steps adim, tohumlar $($seedList -join ','), $Accelerator)"

# 3) gonder
& $Kaggle kernels push -p $kernelDir
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: kernels push"; exit 1 }

if (-not $Wait -and -not $Download) {
	Write-Output "izleme: $Kaggle kernels status $User/$Slug"
	exit 0
}

# 4) durum yoklamasi (GPU oturumu 12 saate kadar surer)
$ref = "$User/$Slug"
while ($true) {
	$status = (& $Kaggle kernels status $ref 2>&1 | Out-String).Trim()
	Write-Output ("[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $status)
	if ($status -match "complete|error|cancel") { break }
	Start-Sleep -Seconds 60
}

if ($Download) {
	$outDir = "ml/runs/kaggle/output/$Out"
	New-Item -ItemType Directory -Force -Path $outDir | Out-Null
	& $Kaggle kernels output $ref -p $outDir
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: kernels output"; exit 1 }
	Write-Output "cikti: $outDir"
}