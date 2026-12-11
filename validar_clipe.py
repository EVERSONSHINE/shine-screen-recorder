import array
import math
import sys
import tempfile
import threading
import wave
import winsound
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QTimer, Signal, Qt
from PySide6.QtGui import QColor, QCursor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from recorder import record


class Target(QWidget):
    started = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Shine - teste de captura")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(640, 360)
        self.move(100, 100)
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#208040"))
        self.setPalette(palette)
        self.index = 0
        self.started.connect(self.status)

    def status(self, value):
        print(value, flush=True)
        if value == "Gravando":
            QTimer.singleShot(2500, self.play)

    def play(self):
        winsound.PlaySound(str(tone), winsound.SND_FILENAME | winsound.SND_ASYNC)

    def move_cursor(self):
        x = 140 if self.index % 2 else 440
        QCursor.setPos(self.mapToGlobal(self.rect().topLeft()).x() + x,
                       self.mapToGlobal(self.rect().topLeft()).y() + 160)
        self.index += 1


app = QApplication(sys.argv)
target = Target()
target.show()
target.raise_()
target.activateWindow()
directory = Path(sys.argv[1])
output = directory / datetime.now().strftime("teste-30s-%Y%m%d-%H%M%S.mp4")
with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=1) as executor:
    tone = Path(tmp) / "tone.wav"
    with wave.open(str(tone), "wb") as wav:
        wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        wav.writeframes(array.array("h", (int(3200 * math.sin(2 * math.pi * 880 * i / 48000))
                                         if (i // 24000) % 2 == 0 else 0 for i in range(48000 * 12))).tobytes())
    timer = QTimer(interval=1500)
    timer.timeout.connect(target.move_cursor)
    timer.start()
    original_cursor = QCursor.pos()
    future = None

    def start():
        global future
        target.move_cursor()
        future = executor.submit(record, output, threading.Event(), ("Microfone", "Sistema"),
                                 "title=" + target.windowTitle(), 30, target.started.emit)

    def poll():
        if future is not None and future.done():
            app.quit()

    QTimer.singleShot(700, start)
    watcher = QTimer(interval=100)
    watcher.timeout.connect(poll)
    watcher.start()
    app.exec()
    QCursor.setPos(original_cursor)
    print(future.result(), flush=True)
