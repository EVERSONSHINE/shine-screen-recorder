param(
    [string]$FfmpegPath = (Join-Path $PSScriptRoot '..\ShineScreenRecorder\ffmpeg.exe'),
    [string]$DependencyPath,
    [switch]$ExternalFfmpeg
)
$ErrorActionPreference = 'Stop'
$mode = if ($ExternalFfmpeg) { '--onedir' } else { '--onefile' }
$dist = if ($ExternalFfmpeg) { Join-Path $PSScriptRoot 'build\release-payload' } else { Join-Path $PSScriptRoot 'dist' }
$work = if ($ExternalFfmpeg) { Join-Path $PSScriptRoot 'build\release-app' } else { Join-Path $PSScriptRoot 'build' }
$project = $PSScriptRoot
$icon = Join-Path $project 'assets\shine-recorder.ico'
$arguments = @(
    '--noconfirm', '--clean', $mode, '--windowed', '--noupx',
    '--name', 'ShineScreenRecorder-v2',
    '--icon', $icon,
    '--add-data', "${icon};assets",
    '--workpath', $work,
    '--distpath', $dist,
    '--specpath', $work
)
if (-not $ExternalFfmpeg) {
    $ffmpeg = (Resolve-Path -LiteralPath $FfmpegPath).Path
    $arguments += '--add-binary', "${ffmpeg};."
}
if ($DependencyPath) {
    $dependencies = (Resolve-Path -LiteralPath $DependencyPath).Path
    $arguments += '--paths', $dependencies
}
$arguments += (Join-Path $project 'app.py')
& python -m PyInstaller @arguments
if ($LASTEXITCODE -ne 0) {
    throw "O PyInstaller encerrou com código $LASTEXITCODE."
}
$relative = if ($ExternalFfmpeg) { 'ShineScreenRecorder-v2\ShineScreenRecorder-v2.exe' } else { 'ShineScreenRecorder-v2.exe' }
$exe = Join-Path $dist $relative
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw 'O executável esperado não foi criado.'
}
Get-Item -LiteralPath $exe
Get-FileHash -LiteralPath $exe -Algorithm SHA256
