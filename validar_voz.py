import array
import math
import sys
import tempfile
import wave
import winsound
from pathlib import Path

from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from app import RecorderWindow
from capture_geometry import CaptureRect
from region_selector import cover_monitor, monitor_geometry


class TestScreen(QWidget):
    def __init__(self, screen, bounds):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.winId()
        self.windowHandle().setScreen(screen)
        self.message = "Teste de voz e som\nAguarde o aviso para falar"
        self.color = QColor("#135684")
        cover_monitor(self, bounds)

    def show_message(self, message, color):
        self.message = message
        self.color = QColor(color)
        self.repaint()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.color)
        panel = QRect(0, 0, 680, 260)
        panel.moveCenter(self.rect().center())
        painter.setPen(Qt.GlobalColor.white)
        painter.setFont(QFont("Segoe UI", 24))
        painter.drawText(panel, Qt.AlignmentFlag.AlignCenter, self.message)


def wait_for(predicate, error, timeout=15000):
    for _ in range(timeout // 25):
        if predicate():
            return
        QTest.qWait(25)
    raise RuntimeError(error)


def tone(directory, frequency):
    path = directory / f"{frequency}.wav"
    rate = 48000
    pcm = array.array("h", (round(2600 * math.sin(2 * math.pi * frequency * sample / rate))
                            for sample in range(round(rate * 1.2))))
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        audio.writeframes(pcm.tobytes())
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)


application = QApplication(sys.argv)
directory = Path(sys.argv[1]).resolve()
directory.mkdir()
window = RecorderWindow(QSettings(str(directory / "teste.ini"), QSettings.Format.IniFormat))
screen = application.primaryScreen()
device, bounds = monitor_geometry(screen)
window.monitor.setCurrentIndex(window.monitor.findData(device))
window.region = CaptureRect(bounds.x + (bounds.width - 800) // 2, bounds.y + (bounds.height - 400) // 2, 800, 400)
window.folder = directory
window.mic.setChecked(True)
window.system.setChecked(True)
fixture = TestScreen(screen, bounds)

try:
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        QTest.qWait(700)
        color = screen.grabWindow(0, (screen.geometry().width() - 700) // 2,
                                  (screen.geometry().height() - 340) // 2, 1, 1).toImage()
        assert color.pixelColor(0, 0).name() == "#135684", "O fundo de teste está encoberto."
        window.action.click()
        wait_for(lambda: window.started is not None, "A primeira captura não começou.")
        fixture.show_message("Primeiro trecho\nAguarde o tom", "#135684")
        tone(temp, 660)
        QTest.qWait(1600)
        fixture.show_message("Fale agora\nShine antes da pausa", "#135684")
        print("Primeiro trecho: fale agora.", flush=True)
        QTest.qWait(6700)

        window.bar.pause.click()
        wait_for(lambda: window.state == "paused", "A pausa não foi concluída.")
        fixture.show_message("Pausado\nAguarde a retomada", "#93103c")
        tone(temp, 440)
        QTest.qWait(3900)
        print("Pausa: o tom de 440 Hz ficou fora do intervalo gravado.", flush=True)

        fixture.show_message("Segundo trecho\nAguarde o tom", "#167654")
        window.bar.pause.click()
        wait_for(lambda: window.started is not None, "A retomada não começou.")
        tone(temp, 880)
        QTest.qWait(1600)
        fixture.show_message("Fale agora\nShine depois da pausa", "#167654")
        print("Segundo trecho: fale agora.", flush=True)
        QTest.qWait(6700)

        window.bar.stop.click()
        wait_for(lambda: window.state == "ready" and window.clip is not None, "O vídeo não foi exportado.")
        print(window.clip, flush=True)
finally:
    window.stop.set()
    window.hotkeys.close()
    window.executor.shutdown(wait=True)
    fixture.close()
    window.close()
