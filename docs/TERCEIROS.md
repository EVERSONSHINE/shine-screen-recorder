# Componentes de terceiros

O projeto usa [Python](https://docs.python.org/3/license.html), [Qt para Python (PySide6)](https://doc.qt.io/qtforpython-6/licenses.html), [PyAudioWPatch](https://pypi.org/project/PyAudioWPatch/) e [FFmpeg](https://ffmpeg.org/legal.html). As ferramentas de empacotamento incluem [PyInstaller](https://pyinstaller.org/), [Inno Setup](https://jrsoftware.org/inno-setup) e MakeAppx, do Windows SDK.

O aplicativo chama o FFmpeg como um executável separado. O build Windows usado nos testes incluiu `libx264` e componentes GPL. Antes de distribuir um instalador ou MSIX com o FFmpeg e as bibliotecas empacotadas, confira as licenças da versão exata de cada dependência e prepare os avisos e o código-fonte correspondente exigidos para a redistribuição.

As instruções de compilação permitem que cada pessoa forneça o seu próprio `ffmpeg.exe`.
