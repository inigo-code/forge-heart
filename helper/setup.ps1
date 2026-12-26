# For running Forge Heart straight from this project folder. dist\Forge Heart Setup.exe is the packed app, and takes over from this one.
# Sets up the PC side of Forge Heart: starts it with Windows, puts it in the Start menu, and lets your own phone through the firewall.
# Safe to run again. -Remove takes all of it away; the paired phones in helper\data stay.
param([switch]$Remove, [switch]$SkipFirewall, [switch]$SkipMenu, [switch]$SkipStart)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$name = 'Forge Heart'
$link = Join-Path ([Environment]::GetFolderPath('Programs')) "$name.lnk"
$settings = Join-Path $here 'data\settings.json'
$port = 7870
if (Test-Path $settings) { $port = (Get-Content $settings -Raw -Encoding UTF8 | ConvertFrom-Json).port }

# Only the home network and Tailscale's own range can reach it, whatever kind of network Windows thinks this is.
$allow = "Remove-NetFirewallRule -DisplayName '$name' -ErrorAction SilentlyContinue; "
if (-not $Remove) { $allow += "New-NetFirewallRule -DisplayName '$name' -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port -RemoteAddress LocalSubnet,100.64.0.0/10 -Profile Any | Out-Null" }
function Set-Firewall {
  # Windows blocks a program for good when its own question about it is closed. That would win over the rule above.
  $exe = & "$here\.venv\Scripts\python.exe" -c "import sys, os; print(os.path.realpath(os.path.join(sys.base_prefix, 'pythonw.exe')))"
  $script:allow += "; Get-NetFirewallApplicationFilter -Program '$exe' -ErrorAction SilentlyContinue | Get-NetFirewallRule | Where-Object Action -eq Block | Remove-NetFirewallRule"
  $code = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($allow))
  try { Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '-NoProfile', '-EncodedCommand', $code; $true } catch { $false }
}

# Until Windows has allowed your phone, the helper answers this PC only.
function Open-ToPhones($file) {
  if (-not (Test-Path $file)) { return }
  $text = [IO.File]::ReadAllText($file) -replace '("host"\s*:\s*)"127\.0\.0\.1"', '$1"0.0.0.0"'
  [IO.File]::WriteAllText($file, $text)
}

if ($Remove) {
  Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
  Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
  if (Test-Path $link) { Remove-Item $link }
  if (-not $SkipFirewall) { [void](Set-Firewall) }
  Write-Host 'Forge Heart no longer starts with Windows.'
  return
}

if (-not (Test-Path "$here\.venv\Scripts\pythonw.exe")) {
  if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first: winget install astral-sh.uv, then run this again.' }
  Push-Location $here
  try { uv sync --frozen --no-dev; if ($LASTEXITCODE) { throw 'The parts it needs did not download. Check your internet and run this again.' } } finally { Pop-Location }
}
$python = "$here\.venv\Scripts\pythonw.exe"

if (-not (Test-Path "$here\forge_heart\page\app\index.html")) { throw 'Build the window first: npm ci, then npm run build, in the pc folder.' }

if (-not $SkipFirewall) {
  Write-Host 'Windows asks once to let your phone reach this PC. Choose Yes.'
  if (Set-Firewall) { Open-ToPhones $settings }
  else { Write-Host 'That was not allowed, so your phone may not find this PC. Run this again to try once more.' -ForegroundColor Yellow }
}

$me = "$env:USERDOMAIN\$env:USERNAME"
$task = @{
  TaskName    = $name
  Description = 'Lets the Forge Heart phone app reach Forge on this PC.'
  Action      = New-ScheduledTaskAction -Execute $python -Argument '-m forge_heart' -WorkingDirectory $here
  Trigger     = New-ScheduledTaskTrigger -AtLogOn -User $me
  Principal   = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
  Settings    = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -Priority 5
}
Register-ScheduledTask @task -Force | Out-Null

if (-not $SkipMenu) {
  $s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
  $s.TargetPath = $python; $s.Arguments = '-m forge_heart open'; $s.WorkingDirectory = $here
  $s.IconLocation = "$here\forge_heart\page\forge-heart.ico"; $s.Description = 'Make pictures with Forge Neo'
  $s.Save()
}
if (-not $SkipStart) {
  # One that is already running starts again, so it always has the newest settings.
  Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
  function Test-Helper { [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) }
  # The new one starts only once the old one has let go of the port, and it has to answer before this says it's done.
  for ($n = 0; $n -lt 40 -and (Test-Helper); $n++) { Start-Sleep -Milliseconds 250 }
  Start-ScheduledTask -TaskName $name
  for ($n = 0; $n -lt 60 -and -not (Test-Helper); $n++) { Start-Sleep -Milliseconds 500 }
  if (-not (Test-Helper)) { throw 'Forge Heart did not start. Run this again. What went wrong is in helper\data\helper.log.' }
  if (-not $SkipMenu) { Start-Process $python -ArgumentList '-m forge_heart open' -WorkingDirectory $here }
}
Write-Host 'Done. Forge Heart starts with Windows from now on. It is in the Start menu.'
