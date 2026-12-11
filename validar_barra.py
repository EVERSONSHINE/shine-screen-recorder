import sys
import threading
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication, QWidget

from app import RecorderWindow
from recorder import record
from windows_controls import user32

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
output = Path(sys.argv[1])
output.mkdir(exist_ok=False)
background = QWidget()
background.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
background.setWindowTitle("Shine - fundo de teste da tela inteira")
background.setStyleSheet("background-color: #267952")
background.winId()
background.windowHandle().setScreen(app.primaryScreen())
background.setGeometry(app.primaryScreen().geometry())
background.showFullScreen()
window = RecorderWindow()
window.folder = output
window.mic.setChecked(False)
window.system.setChecked(False)
window.show()
assert not window.hotkeys.failed, window.hotkeys.failed
phase = "countdown"
kbd = user32.keybd_event


def hotkey(key):
    assert user32.GetForegroundWindow() == int(background.winId()), "Fundo de teste sem foco"
    for vk in (0x11, 0x10, ord(key)):
        kbd(vk, 0, 0, 0)
    for vk in (ord(key), 0x10, 0x11):
        kbd(vk, 0, 2, 0)


def focus_background():
    background.raise_()
    background.activateWindow()
    from ctypes import wintypes
    user32.WindowFromPoint.argtypes = (wintypes.POINT,)
    user32.WindowFromPoint.restype = wintypes.HWND
    center = background.screen().geometry().center()
    assert user32.WindowFromPoint(wintypes.POINT(center.x(), center.y())) == int(background.winId()), 'Fundo de teste encoberto'
    user32.SetCursorPos(center.x(), center.y())
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)


def step():
    global phase
    try:
        if phase == "countdown" and window.started and window.elapsed == 0:
            assert window.state == "recording" and window.bar.isVisible() and not window.isVisible()
            bounds = window.bar.geometry()
            print(f"BAR {bounds.x()} {bounds.y()} {bounds.width()} {bounds.height()}", flush=True)
            focus_background()
            phase = "recording"
        elif phase == "recording" and window.elapsed == 0 and window.bar.indicator.text().endswith("00:00:02"):
            print("Pausa por atalho com outra janela em foco", flush=True)
            phase = "pausing"
            hotkey("P")
        elif phase == "pausing" and window.state == "paused":
            phase = "paused"
            print('Retomada por atalho', flush=True)
            QTimer.singleShot(1500, lambda: hotkey('P'))
        elif phase == "paused" and window.started:
            phase = "resumed"
        elif phase == "resumed" and window.bar.indicator.text().endswith("00:00:04"):
            phase = "stopping"
            print('Parada por atalho', flush=True)
            hotkey('R')
        elif phase == "stopping" and window.clip:
            print("Captura real:", window.clip, flush=True)
            assert window.state == "ready" and window.open_clip.isVisible()
            app.quit()
    except Exception as error:
        print(repr(error), flush=True)
        app.exit(1)


def control():
    global positive
    positive = window.executor.submit(record, output / "controle-barra-visivel.mp4",
                                      threading.Event(), (), "desktop", 2)
    QTimer.singleShot(100, finish)


def finish():
    if positive.done():
        print("Controle positivo:", positive.result()[0], flush=True)
        app.quit()
    else:
        QTimer.singleShot(100, finish)


timer = QTimer(interval=100)
timer.timeout.connect(step)
timer.start()
def verify_background_and_start():
    screen = app.primaryScreen()
    image = screen.grabWindow(0, 64, 96, 1, 1).toImage()
    rgb = image.pixelColor(0, 0).getRgb()[:3]
    print("Fundo:", screen.geometry(), rgb, flush=True)
    if rgb != (38, 121, 82):
        app.exit(3)
        return
    if "--controle" in sys.argv:
        global phase
        window.hide()
        window.bar.indicator.setText("Gravando · 00:00:04")
        window.bar.adjustSize()
        window.bar.position()
        window.bar.show()
        bounds = window.bar.geometry()
        print(f"CONTROL_BAR {bounds.x()} {bounds.y()} {bounds.width()} {bounds.height()}", flush=True)
        phase = "control"
        QTimer.singleShot(400, control)
    else:
        window.action.click()

QTimer.singleShot(900, verify_background_and_start)
QTimer.singleShot(25000, lambda: app.exit(2))
exit_code = app.exec()
window.hotkeys.close()
window.stop.set()
window.executor.shutdown(wait=True)
sys.exit(exit_code)
