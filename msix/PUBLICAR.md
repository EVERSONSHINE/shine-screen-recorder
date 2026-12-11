# Publicação do Shine Screen Recorder na Microsoft Store

A prévia é um MSIX x64, em português do Brasil, para Windows 11. A identidade da prévia é provisória. Gere o pacote da Store depois que a conta da empresa e a reserva do aplicativo estiverem concluídas.

1. No Partner Center, reserve o nome do aplicativo e copie os valores exatos de `Package/Identity/Name`, `Package/Identity/Publisher` e `Package/Properties/PublisherDisplayName`, na página **Identidade do produto**.
2. Execute o comando abaixo na pasta da v2, usando os valores copiados e o caminho do MakeAppx do Windows SDK. A pasta `build/msix-payload/ShineScreenRecorder-v2` deve conter a versão PyInstaller em modo onedir. Ela já foi gerada para esta versão.
3. Abra uma submissão MSIX da Microsoft Store e use o arquivo `dist/ShineScreenRecorder-v2-2.0.0.0-x64-store.msix`. A Microsoft assina o pacote aprovado. A etapa de submissão também pede uma política de privacidade publicada, informações da listagem e uma justificativa de `runFullTrust`. Revise os termos de redistribuição das bibliotecas e do build GPL do FFmpeg antes de publicar.

```powershell
.\empacotar-msix.ps1 -MakeAppxPath 'CAMINHO\MakeAppx.exe' `
    -IdentityName 'VALOR_DO_NAME' `
    -Publisher 'VALOR_DO_PUBLISHER' `
    -PublisherDisplayName 'VALOR_DO_PUBLISHERDISPLAYNAME'
```

O aplicativo usa APIs de desktop para selecionar monitores, capturar a tela e o áudio local com FFmpeg e WASAPI, registrar atalhos globais e gerenciar a janela da gravação. A permissão de microfone corresponde à fonte de áudio que a pessoa pode ativar ou desativar na interface.

[Checklist oficial do pacote MSIX](https://learn.microsoft.com/en-us/windows/apps/publish/store-readiness-checklist)
