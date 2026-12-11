# Shine Screen Recorder

Gravador de tela para Windows 11 x64, com interface em português do Brasil. Grave demonstrações e tutoriais em MP4 com o cursor, sua voz e o áudio do computador.

## Recursos

- Gravação de um monitor inteiro ou de uma área selecionada.
- Seleção de região por mouse ou teclado, com dimensões em tempo real. Use as setas para mover, Shift + setas para redimensionar, Enter para confirmar e Esc para cancelar.
- Microfone e som do computador selecionáveis. Com as duas fontes ativas, o MP4 contém a mixagem padrão e uma faixa separada por fonte.
- Contagem regressiva, barra flutuante com cronômetro e botão de pausa, e controles na bandeja quando o Windows não consegue excluir a barra da captura.
- Atalhos globais **Ctrl+Shift+R** para iniciar ou parar e **Ctrl+Shift+P** para pausar ou retomar.
- Progresso de exportação medido pelo FFmpeg. Os arquivos brutos ficam disponíveis para recuperar a gravação se a exportação falhar.
- Ações **Abrir vídeo**, **Abrir pasta** e **Copiar arquivo** para conferir e compartilhar o MP4.

## Instalar no Windows

1. Instale o FFmpeg no PowerShell com `winget install --id Gyan.FFmpeg --exact`. Se preferir, use um build para Windows indicado pelo projeto FFmpeg e coloque a pasta do `ffmpeg.exe` no PATH.
2. Abra um PowerShell novo e confirme com `ffmpeg -version`.
3. Baixe **ShineScreenRecorder-v2-Setup-FFmpeg-externo.exe** na [release v2.0.0](https://github.com/EVERSONSHINE/shine-screen-recorder/releases/tag/v2.0.0), execute o instalador e abra **Shine Screen Recorder v2** no menu Iniciar.

## Executar a partir do código

Use Windows 11 x64, Python 3.14 x64 e um build Windows do FFmpeg com suporte a `gdigrab`, `libx264` e AAC. Instale o FFmpeg de uma fonte indicada pelo projeto e confirme que `ffmpeg.exe` está no PATH.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ffmpeg -version
.\.venv\Scripts\python.exe app.py
```

[Downloads oficiais do FFmpeg](https://ffmpeg.org/download.html)

## Como gravar

1. Escolha o monitor ou clique em **Escolher área**.
2. Confira as opções de microfone e áudio do computador e clique em **Gravar**.
3. Use a barra flutuante ou os atalhos globais para pausar, retomar e parar.
4. Aguarde a exportação. Use **Copiar arquivo** e `Ctrl+V` no aplicativo de destino para tentar anexar o MP4.

O destino padrão é a pasta **Vídeos** do Windows. Em caso de falha de exportação, use **Abrir pasta de recuperação** para localizar os trechos e logs. Depois de corrigir espaço ou permissões, **Tentar exportar novamente** retoma a exportação na mesma sessão do aplicativo.

## Compilação e validação

- [Executável único e instalador Windows](docs/COMPILACAO.md)
- [Testes executados e limitações](docs/VALIDACAO.md)
- [Privacidade e funcionamento local](docs/PRIVACIDADE.md)
- [Histórico de versões](CHANGELOG.md)
- [Dependências de terceiros e redistribuição](docs/TERCEIROS.md)

O repositório contém o código e os arquivos de compilação. O instalador público fica na página de releases.
