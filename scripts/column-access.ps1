# Windows PowerShell. Values are encrypted by DPAPI for this Windows user and computer.
param(
  [Parameter(Mandatory=$true)][ValidateSet('Create','Show','Local','Drill','Remote')][string]$Action,
  [Parameter(Mandatory=$true)][ValidatePattern('^[a-z0-9-]{1,36}$')][string]$EnvironmentName,
  [string]$Column,
  [string]$Destination,
  [string]$Socket
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows DPAPI is required.' }
$root = Join-Path $env:LOCALAPPDATA 'LambNexusHub'
$file = Join-Path $root "$EnvironmentName.clixml"
$names = 'lamb_official','lamb_crypto','lamb_security','lamb_ai','lamb_dev','lamb_frontier'
if ($Action -eq 'Create') {
  New-Item -ItemType Directory -Path $root -Force | Out-Null
  if (Test-Path -LiteralPath $file) { throw 'Vault already exists. It was not modified.' }
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  try {
    $records = foreach ($name in $names) {
      $bytes = New-Object byte[] 30
      $rng.GetBytes($bytes)
      $password = [Convert]::ToBase64String($bytes).Replace('+','-').Replace('/','_')
      [PSCredential]::new($name,(ConvertTo-SecureString -String $password -AsPlainText -Force))
    }
    $records | Export-Clixml -LiteralPath $file -NoClobber
  } finally {
    $rng.Dispose()
    $password = $null
  }
  Write-Host "Protected vault created at $file"
  exit
}
$credentials = @(Import-Clixml -LiteralPath $file)
if ($credentials.Count -ne 6 -or (Compare-Object $names $credentials.UserName)) { throw 'Incorrect vault.' }
if ($Action -eq 'Show') {
  $item = $credentials | Where-Object { $_.UserName -eq $Column }
  if (!$item) { throw 'Select an exact column username with -Column.' }
  Add-Type -AssemblyName System.Windows.Forms
  [void][Windows.Forms.MessageBox]::Show($item.GetNetworkCredential().Password,"Lamb Nexus | $Column")
  exit
}
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$values = @{}
try {
  foreach ($credential in $credentials) { $values[$credential.UserName] = $credential.GetNetworkCredential().Password }
  if ($Action -eq 'Local' -and $EnvironmentName -eq 'local') {
    $values | ConvertTo-Json -Compress | & .venv/Scripts/python.exe backend/manage.py activate_columns --apply
  } elseif ($Action -eq 'Drill' -and $EnvironmentName -eq 'drill') {
    $values | ConvertTo-Json -Compress | docker compose --env-file .runtime/drill/compose.env -f compose.production.yaml exec -T api python manage.py activate_columns --apply
  } elseif ($Action -eq 'Remote' -and $EnvironmentName -eq 'production' -and $Destination -match '^[a-z_][a-z0-9_-]*@[a-zA-Z0-9.-]+$' -and $Socket -match '^/tmp/lnh-[A-Za-z0-9.-]+/hub$') {
    $remote = 'cd ~/lamb-nexus-hub/repo && sudo -n docker compose --env-file .runtime/production/compose.env -f compose.production.yaml -f .runtime/production/shared.yaml exec -T api python manage.py activate_columns --apply'
    $values | ConvertTo-Json -Compress | wsl.exe -d Ubuntu-24.04 --exec ssh -S $Socket -o BatchMode=yes -o ProxyCommand=false -T $Destination $remote
  } else { throw 'Target and vault must match.' }
  if ($LASTEXITCODE) { throw 'Initialization failed. Keep the existing vault for retry.' }
} finally {
  $values.Clear()
}
