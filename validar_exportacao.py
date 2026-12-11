import hashlib
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import RecorderWindow
from recorder import export_percent, find_ffmpeg, media_duration


def wait_for(condition, message, timeout=30000):
    for _ in range(timeout // 20):
        if condition():
            return
        QTest.qWait(20)
    raise AssertionError(message)


def run_ffmpeg(*args):
    return subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args],
                          check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def fingerprints(paths):
    return {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


assert export_percent("out_time_us=1500000", 3.0) == 50
assert export_percent("out_time_us=3100000", 3.0) == 99
assert export_percent("progress=end", 3.0) is None

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
app = QApplication(sys.argv)
directory = Path(sys.argv[1]).resolve()
directory.mkdir()
job = directory / "shine-sessao-validacao"
job.mkdir()
ffmpeg = find_ffmpeg()
parts = []
for index in range(2):
    part = job / f"trecho-{index:04d}"
    part.mkdir()
    parts.append(part)
    run_ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30", "-t", "24",
               "-c:v", "libx264", "-preset", "ultrafast", str(part / "captura.mkv"))
    for name, frequency in (("Microfone.wav", 470 + index * 40), ("Sistema.wav", 880)):
        run_ffmpeg("-f", "lavfi", "-i", f"sine=frequency={frequency}:sample_rate=48000:duration=24",
                   "-c:a", "pcm_s16le", str(part / name))

raw = fingerprints([path for part in parts for path in part.iterdir()])
blocked_target = job / "parte-0002.mp4"
blocked_target.mkdir()
output = directory / "gravacao-recuperada.mp4"

window = RecorderWindow(QSettings(str(directory / "teste.ini"), QSettings.Format.IniFormat))
window.parts = parts
window.output = output
window.warnings = []
history = []
window.export_progress.connect(lambda stage, value: history.append((stage, value)))

try:
    window.publish()
    assert window.progress.isVisible() and not window.action.isEnabled()
    wait_for(lambda: window.state == "ready" and window.pending_export, "A falha não apareceu na janela.")
    assert "A exportação falhou" in window.status.text()
    assert window.retry.isVisible() and window.open_recovery.isVisible()
    assert not output.exists()
    assert fingerprints(raw) == raw
    assert (job / "parte-0001.mp4").is_file()
    assert "parte-0002.mp4" in (parts[1] / "exportacao.log").read_text(errors="replace")
    assert ("Exportando trecho 2/2", 100) not in history
    with patch.object(QDesktopServices, "openUrl", return_value=True) as open_url:
        window.open_recovery.click()
        assert Path(open_url.call_args.args[0].toLocalFile()) == job
    print("Falha real do FFmpeg: seis arquivos brutos preservados byte a byte; pasta de recuperação disponível.", flush=True)

    blocked_target.rmdir()
    history.clear()
    window.retry.click()
    wait_for(lambda: window.state == "ready" and window.clip == output, "O novo MP4 não foi publicado.")
    assert output.is_file() and not job.exists()
    duration = media_duration(ffmpeg, output)
    assert duration is not None and abs(duration - 48) < 0.35, duration
    info = subprocess.run([ffmpeg, "-hide_banner", "-i", str(output)], capture_output=True).stderr
    for title in (b"Mixagem", b"Microfone", b"Sistema"):
        assert title in info, (title, info)
    run_ffmpeg("-i", str(output), "-map", "0", "-f", "null", "-")
    assert window.open_folder.isVisible() and not window.retry.isVisible()
    with patch.object(QDesktopServices, "openUrl", return_value=True) as open_url:
        window.open_folder.click()
        assert Path(open_url.call_args.args[0].toLocalFile()) == directory
    window.copy_clip.click()
    assert Path(app.clipboard().mimeData().urls()[0].toLocalFile()) == output
    assert any(0 < value < 99 for stage, value in history if value is not None), history
    assert ("Unindo trechos", 100) in history
    print(f"MP4 recuperado e decodificado: {duration:.2f}s, com mixagem e duas faixas separadas.", flush=True)
    print("Progresso observado:", history, flush=True)
    print("Abrir pasta aponta para o destino e Copiar arquivo fornece o MP4 ao clipboard.", flush=True)
finally:
    app.clipboard().clear()
    window.hotkeys.close()
    window.executor.shutdown(wait=True)
