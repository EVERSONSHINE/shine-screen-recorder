param(
    [string]$FfmpegPath = (Join-Path $PSScriptRoot '..\ShineScreenRecorder\ffmpeg.exe'),
    [string]$DependencyPath
)
$ErrorActionPreference = 'Stop'
$ffmpeg = (Resolve-Path -LiteralPath $FfmpegPath).Path
$project = $PSScriptRoot
$arguments = @(
    '--noconfirm', '--clean', '--onefile', '--windowed', '--noupx',
    '--name', 'ShineScreenRecorder-v2',
    '--workpath', (Join-Path $project 'build'),
    '--distpath', (Join-Path $project 'dist'),
    '--specpath', (Join-Path $project 'build'),
    '--add-binary', "${ffmpeg};."
)
if ($DependencyPath) {
    $dependencies = (Resolve-Path -LiteralPath $DependencyPath).Path
    $arguments += '--paths', $dependencies
}
$arguments += (Join-Path $project 'app.py')
& python -m PyInstaller @arguments
if ($LASTEXITCODE -ne 0) {
    throw "O PyInstaller encerrou com código $LASTEXITCODE."
}
$exe = Join-Path $project 'dist\ShineScreenRecorder-v2.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw 'O executável esperado não foi criado.'
}
Get-Item -LiteralPath $exe
Get-FileHash -LiteralPath $exe -Algorithm SHA256
