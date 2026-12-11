[CmdletBinding()]
param(
    [Parameter(Mandatory, ParameterSetName='Preview')]
    [switch]$Preview,

    [Parameter(Mandatory, ParameterSetName='Store')]
    [ValidatePattern('^[A-Za-z0-9.-]{3,50}$')]
    [string]$IdentityName,

    [Parameter(Mandatory, ParameterSetName='Store')]
    [ValidateNotNullOrEmpty()]
    [string]$Publisher,

    [Parameter(Mandatory, ParameterSetName='Store')]
    [ValidateNotNullOrEmpty()]
    [string]$PublisherDisplayName,

    [Parameter(Mandatory)]
    [string]$MakeAppxPath,

    [ValidatePattern('^\d+\.\d+\.\d+\.0$')]
    [string]$Version = '2.0.0.0',

    [string]$PayloadPath = (Join-Path $PSScriptRoot 'build\msix-payload\ShineScreenRecorder-v2')
)
$ErrorActionPreference = 'Stop'

$tool = (Resolve-Path -LiteralPath $MakeAppxPath).Path
$payload = (Resolve-Path -LiteralPath $PayloadPath).Path
if (-not (Test-Path -LiteralPath (Join-Path $payload 'ShineScreenRecorder-v2.exe') -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $payload '_internal\ffmpeg.exe') -PathType Leaf)) {
    throw 'Compile a versão PyInstaller em modo onedir antes de gerar o MSIX.'
}
$source = Join-Path $PSScriptRoot 'msix'
$assets = Join-Path $source 'Assets'
[xml]$manifest = Get-Content -LiteralPath (Join-Path $source 'AppxManifest.xml') -Raw
$manifest.Package.Identity.SetAttribute('Version', $Version)

if ($Preview) {
    $filename = "ShineScreenRecorder-v2-$Version-x64-previa.msix"
} else {
    if ($Publisher -eq 'CN=Shine Preview' -or $IdentityName -eq 'Shine.ScreenRecorder.Preview') {
        throw 'Use a identidade exata do Partner Center para o pacote da Store.'
    }
    $manifest.Package.Identity.SetAttribute('Name', $IdentityName)
    $manifest.Package.Identity.SetAttribute('Publisher', $Publisher)
    $manifest.Package.Properties.PublisherDisplayName = $PublisherDisplayName
    $filename = "ShineScreenRecorder-v2-$Version-x64-store.msix"
}

$work = Join-Path $PSScriptRoot 'build\msix-package'
$dist = Join-Path $PSScriptRoot 'dist'
[void](New-Item -Path $work,$dist -ItemType Directory -Force)
$manifestFile = Join-Path $work 'AppxManifest.xml'
$manifest.Save($manifestFile)
$mapFile = Join-Path $work 'mapping.txt'
$lines = @(
    '[Files]'
    ('"{0}" "AppxManifest.xml"' -f $manifestFile)
    foreach ($file in Get-ChildItem -LiteralPath $assets -File -Filter '*.png') {
        '"{0}" "Assets\{1}"' -f $file.FullName,$file.Name
    }
    foreach ($file in Get-ChildItem -LiteralPath $payload -File -Recurse) {
        '"{0}" "{1}"' -f $file.FullName,$file.FullName.Substring($payload.Length + 1)
    }
)
$lines | Set-Content -LiteralPath $mapFile -Encoding Unicode
$output = Join-Path $dist $filename
& $tool pack /f $mapFile /p $output /o
if ($LASTEXITCODE -ne 0) { throw "O MakeAppx retornou $LASTEXITCODE." }

Get-Item -LiteralPath $output | Select-Object FullName,Length
