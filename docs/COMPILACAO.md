# Compilar no Windows

## Executável único

No PowerShell, instale as dependências e o PyInstaller num ambiente Python 3.14 x64. O script `empacotar.ps1` usa o FFmpeg que você indicar e gera `dist/ShineScreenRecorder-v2.exe` com Python, Qt e FFmpeg incluídos.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
.\empacotar.ps1 -FfmpegPath (Get-Command ffmpeg.exe).Source
```

Se o PowerShell da organização bloquear a ativação do ambiente, execute as etapas em um ambiente Python autorizado pela TI.

## Instalador

Com [Inno Setup 7](https://jrsoftware.org/inno-setup) disponível, compile o instalador a partir da raiz do projeto. Se `ISCC.exe` não estiver no PATH, use seu caminho completo.

```powershell
ISCC.exe instalador.iss
```

O resultado é `dist/ShineScreenRecorder-v2-Setup.exe`. Ele instala para o usuário atual, cria um atalho no menu Iniciar e oferece um atalho opcional na área de trabalho. O executável instalado inclui o FFmpeg. Uma compilação local sai sem assinatura digital, e o Windows pode exibir um aviso conforme a política do PC.

## MSIX opcional

A distribuição escolhida para a v2 é o instalador Windows. Os arquivos para MSIX continuam disponíveis para quem precisar gerar esse formato.

```powershell
$ffmpeg = (Get-Command ffmpeg.exe).Source
python -m PyInstaller --onedir --windowed --noupx --name ShineScreenRecorder-v2 `
    --workpath build/msix-app --specpath build/msix-app --distpath build/msix-payload `
    --add-binary "${ffmpeg};." app.py
.\empacotar-msix.ps1 -Preview -MakeAppxPath 'CAMINHO\MakeAppx.exe'
```

Para identidade de produção e envio à Microsoft Store, consulte o [guia MSIX](../msix/PUBLICAR.md).

## Reproduzir o instalador público

A release do GitHub usa FFmpeg fornecido pelo usuário. O PyInstaller deixa as bibliotecas de runtime como arquivos separados e o Inno Setup inclui o aplicativo e a pasta de licenças.

1. Após instalar as dependências de desenvolvimento, execute `.\empacotar.ps1 -ExternalFfmpeg` no PowerShell.
2. Em `build/release-notices/`, coloque uma cópia de [AVISOS-WINDOWS.txt](AVISOS-WINDOWS.txt), os arquivos de licença do Python e PyAudioWPatch das versões do build e os textos [LGPL 3.0](https://www.gnu.org/licenses/lgpl-3.0.txt) e [GPL 3.0](https://www.gnu.org/licenses/gpl-3.0.txt).
3. Execute `ISCC.exe /DExternalFfmpeg instalador.iss`. O resultado é `dist/ShineScreenRecorder-v2-Setup-FFmpeg-externo.exe`.
