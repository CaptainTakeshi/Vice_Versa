# Build, cook, stage and archive the game with the proven UAT flow.
# Kismet's MCP server starts inside the cook editor too. Give it a free port so it
# does not fight the open editor's server on 8323, and never ignore cook errors.
# World Partition generates the runtime cells for the selected world.
param(
    [string]$EngineRoot = "C:\Users\Administrator\Epic Games\UE_5.8",
    [string]$Map = "/Game/ViceVersa/Maps/L_PaperFlorida",
    [string]$ClientConfig = "Development"
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ProjectFile = Join-Path $ProjectRoot "Vice_Versa.uproject"
$ArchiveDir = Join-Path $ProjectRoot "Saved\Packaged\LoadCheck"
$LogDir = Join-Path $ProjectRoot "Saved\Logs"
$Dotnet = Join-Path $EngineRoot "Engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
$UatDir = Join-Path $EngineRoot "Engine\Binaries\DotNET\AutomationTool"
$Uat = Join-Path $UatDir "AutomationTool.dll"

foreach ($Path in @($ProjectFile, $Dotnet, $Uat)) {
    if (-not (Test-Path $Path)) { throw "Missing: $Path" }
}
New-Item -ItemType Directory -Force -Path $LogDir, $ArchiveDir | Out-Null
$Log = Join-Path $LogDir ("package-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")

# Pick a free loopback port for the cook editor's Kismet MCP server.
$Listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$Listener.Start()
$KismetPort = ([System.Net.IPEndPoint]$Listener.LocalEndpoint).Port
$Listener.Stop()
$env:KISMETAI_PORT = "$KismetPort"

$UatArgs = @(
    "AutomationTool.dll", "BuildCookRun",
    "-project=$ProjectFile",
    "-noP4", "-nop4",
    "-platform=Win64",
    "-clientconfig=$ClientConfig",
    "-build", "-cook",
    "-map=$Map",
    "-stage", "-pak",
    "-archive",
    "-archivedirectory=$ArchiveDir",
    "-unattended", "-utf8output", "-nocompileeditor", "-log"
)

# Only legacy builds use the separate chunk-map manifest.
$ChunkManifest = Join-Path $ProjectRoot "Saved\FloridaState\out\manifest.json"
if ($Map -eq "/Game/ViceVersa/Maps/L_ViceVersa" -and (Test-Path -LiteralPath $ChunkManifest)) {
    $ChunkNames = (Get-Content -Raw -LiteralPath $ChunkManifest | ConvertFrom-Json).chunks | ForEach-Object { $_.name }
    if ($ChunkNames) {
        $UatArgs += "-MapsToCook=$($ChunkNames -join '+')"
        Write-Host "Florida state chunks: $($ChunkNames.Count) maps added with -MapsToCook"
    }
    else {
        Write-Warning "Florida state chunk manifest $ChunkManifest has no chunk names - the package will cook WITHOUT the streamed state chunks."
    }
}
elseif ($Map -eq "/Game/ViceVersa/Maps/L_ViceVersa") {
    Write-Warning "Florida state chunk manifest not found at $ChunkManifest - the package will cook WITHOUT the streamed state chunks."
}

Push-Location $UatDir
try {
    $Output = & $Dotnet @UatArgs 2>&1
    $Exit = $LASTEXITCODE
}
finally {
    Pop-Location
}

$Output | Out-File -FilePath $Log -Encoding utf8
$Output | Write-Host

if ($Exit -ne 0) {
    Write-Host "BuildCookRun failed with exit code $Exit. Log: $Log"
    exit $Exit
}

Write-Host "Package built. Cook Kismet port: $KismetPort. Log: $Log"
