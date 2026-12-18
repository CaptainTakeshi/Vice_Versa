<#
  editor-restart-guard.ps1 - the only path an AI agent may use to restart the Unreal editor.

  It refuses unless the user said yes in the chat, and it logs every request.

  An agent runs it like this, and only after a clear yes from the user:
    powershell -File tools\editor-restart-guard.ps1 -Reason "header change: new UPROPERTY" -UserApproved

  Live Coding is on in this project, so most changes need no restart at all.
  Added 2026-12-12 because agents kept relaunching the editor for small edits.
#>
[CmdletBinding()]
param(
    [string] $Reason = "",
    [switch] $UserApproved,
    [string] $Map = "",
    [string] $UnrealEnginePath = "",
    [switch] $SkipBuild,
    [switch] $StrictRebuild,
    [switch] $Clean
)

$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $projectDir 'Saved\AgentLogs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$logFile = Join-Path $logDir 'editor-restarts.log'
$stamp = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')

function Write-Log([string] $text) {
    Add-Content -LiteralPath $logFile -Value ("{0} {1}" -f $stamp, $text) -Encoding ASCII
}

if (-not $UserApproved) {
    Write-Output ''
    Write-Output 'REFUSED: no restart without the user saying yes in the chat.'
    Write-Output ''
    Write-Output 'Live Coding is on. Use it:'
    Write-Output '  - .cpp function body change: Ctrl+Alt+F11. No restart.'
    Write-Output '  - Blueprint, material, widget, level, data or Python change: no build, no restart.'
    Write-Output ''
    Write-Output 'Restart only for a header, Build.cs, Target.cs, .uproject or new-file change, plugin code,'
    Write-Output 'or a Live Coding patch that failed. Ask the user first, then run again with:'
    Write-Output '  -UserApproved -Reason "<what changed and why a restart is needed>"'
    Write-Output ''
    Write-Log ("REFUSED (no -UserApproved): " + $Reason)
    exit 2
}

if ([string]::IsNullOrWhiteSpace($Reason)) {
    Write-Output 'REFUSED: give the reason with -Reason "<what changed and why a restart is needed>".'
    Write-Log 'REFUSED (no -Reason)'
    exit 2
}

$launcher = Join-Path $projectDir 'Plugins\VibeUE\BuildAndLaunchGame.ps1'
if (-not (Test-Path -LiteralPath $launcher)) {
    Write-Output "ERROR: launcher not found: $launcher"
    Write-Log ("ERROR launcher missing: " + $launcher)
    exit 1
}

# Splat a hashtable so the launcher sees named parameters. An array splat passes
# every element as a positional value, so '-Map' became the value of the first
# positional parameter (ReadyTimeoutSec) and the launch failed.
$launchArgs = @{}
if (-not [string]::IsNullOrWhiteSpace($Map)) { $launchArgs['Map'] = $Map }
if (-not [string]::IsNullOrWhiteSpace($UnrealEnginePath)) { $launchArgs['UnrealEnginePath'] = $UnrealEnginePath }
if ($SkipBuild) { $launchArgs['SkipBuild'] = $true }
if ($StrictRebuild) { $launchArgs['StrictRebuild'] = $true }
if ($Clean) { $launchArgs['Clean'] = $true }

$argText = ($launchArgs.GetEnumerator() | ForEach-Object { "-$($_.Key) $($_.Value)" }) -join ' '
Write-Log ("APPROVED: " + $Reason + " | args: " + $argText)
Write-Output ("Restarting the editor. Reason: " + $Reason + " | args: " + $argText)
& $launcher @launchArgs
exit $LASTEXITCODE
