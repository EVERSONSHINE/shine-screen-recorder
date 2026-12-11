# Validação

## Testes automatizados

```powershell
python -m unittest -v
```

A suíte cobre os argumentos de captura e cursor, a conversão de coordenadas com origem negativa e escala mista, a mixagem das duas fontes, o cálculo do progresso e a publicação do caminho do arquivo salvo.

## Testes manuais executados na v2

| Área | Resultado observado |
| --- | --- |
| Seleção de região | Arraste, ajuste por teclado, Enter e Esc em dois monitores de 100% e 125%. Os recortes gravados foram conferidos por resolução e conteúdo. |
| Barra flutuante | Comparação de 124 quadros de uma gravação normal com 60 quadros de controle. A barra ficou fora da gravação normal e apareceu no controle. |
| Áudio e pausa | Voz e som do computador antes e depois da pausa. O fundo e o tom usados durante a pausa ficaram fora do MP4. |
| Recuperação | Uma falha real no segundo trecho preservou seis arquivos brutos. A nova tentativa gerou um MP4 de 48,02 s com mixagem e duas faixas separadas. |
| Compartilhamento | Ctrl+V abriu uma prévia de vídeo no WhatsApp Desktop e anexou o MP4 a um rascunho no Outlook. |
| Interface | Controles principais visíveis e com foco por teclado em temas claro e escuro com escala de 150% simulada. |
| Instalação | Instalação por usuário, abertura pelo atalho do menu Iniciar e desinstalação verificadas no Windows 11. O desinstalador preservou o arquivo criado após a instalação. |

O funcionamento em um segundo PC sem Python ou FFmpeg instalados, a desconexão física de um monitor durante o fluxo e a leitura com NVDA e Narrador ainda precisam de teste.

Os scripts `validar_*.py` são ferramentas de desenvolvimento para cenários individuais. Alguns abrem fundos em tela inteira, movem o cursor, tocam tons ou capturam microfone e som do sistema. Execute-os somente em um ambiente de teste e com consentimento das pessoas que possam ser gravadas.
