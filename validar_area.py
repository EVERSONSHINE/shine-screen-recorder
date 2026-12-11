import ctypes
import re
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from app import RecorderWindow
from recorder import find_ffmpeg
from ctypes import wintypes
from region_selector import cover_monitor, monitor_geometry
from windows_controls import user32


COLORS = [(36, 120, 72), (45, 92, 171)]
MARKER = (203, 56, 74)
X, Y, WIDTH, HEIGHT = 240, 216, 240, 144
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.WindowFromPoint.argtypes = (wintypes.POINT,)
user32.WindowFromPoint.restype = ctypes.c_void_p
user32.GetAncestor.argtypes = (ctypes.c_void_p, ctypes.c_uint)
user32.GetAncestor.restype = ctypes.c_void_p


def click_choose_area(window):
    window.raise_()
    window.activateWindow()
    QTest.qWait(200)
    button = window.choose_area
    pos = button.mapToGlobal(button.rect().center())
    screen = window.screen()
    device, bounds = monitor_geometry(screen)
    offset = pos - screen.geometry().topLeft()
    x = bounds.x + round(offset.x() * screen.devicePixelRatio())
    y = bounds.y + round(offset.y() * screen.devicePixelRatio())
    target = user32.WindowFromPoint(wintypes.POINT(x, y))
    assert user32.GetAncestor(target, 2) == int(window.winId()), "Botão de teste encoberto."
    user32.SetCursorPos(x, y)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    wait_for(lambda: window.selector is not None, "O seletor não abriu.", 1500)


class Background(QWidget):
    def __init__(self, screen, color):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.color = color
        self.winId()
        self.windowHandle().setScreen(screen)
        self.setGeometry(screen.geometry())
        cover_monitor(self, monitor_geometry(screen)[1])

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(*self.color))
        painter.fillRect(QRect(X + 44, Y + 42, 56, 36), QColor(*MARKER))


def wait_for(condition, message, timeout=12000):
    for _ in range(timeout // 25):
        if condition():
            return
        QTest.qWait(25)
    raise AssertionError(message)


def send_key(widget, key, shift=False):
    wait_for(lambda: user32.GetForegroundWindow() == int(widget.winId()), "O seletor não recebeu foco.", 1500)
    if shift:
        user32.keybd_event(0x10, 0, 0, 0)
        QTest.qWait(60)
    scan = user32.MapVirtualKeyW(key, 0)
    flags = 1 if key in (0x25, 0x26, 0x27, 0x28) else 0
    user32.keybd_event(key, scan, flags, 0)
    QTest.qWait(80)
    user32.keybd_event(key, scan, flags | 2, 0)
    if shift:
        QTest.qWait(60)
        user32.keybd_event(0x10, 0, 2, 0)
    QTest.qWait(250)


def drag(overlay, screen, bounds):
    wait_for(lambda: user32.GetForegroundWindow() == int(overlay.winId()), "O seletor não recebeu foco.", 1500)
    ratio = screen.devicePixelRatio()
    user32.SetCursorPos(bounds.x + round(X * ratio), bounds.y + round(Y * ratio))
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    QTest.qWait(100)
    user32.SetCursorPos(bounds.x + round((X + WIDTH - 1) * ratio),
                       bounds.y + round((Y + HEIGHT - 1) * ratio))
    QTest.qWait(100)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    wait_for(lambda: overlay.anchor is None and overlay.physical_selection() is not None, "O arraste não selecionou uma área.", 1500)


def read_pixel(clip, x, y):
    data = subprocess.check_output([find_ffmpeg(), "-v", "error", "-ss", "0.25", "-i", str(clip),
                                    "-vf", f"format=rgb24,crop=1:1:{x}:{y}:exact=1", "-frames:v", "1",
                                    "-f", "rawvideo", "-"], stderr=subprocess.PIPE)
    assert len(data) == 3, data
    return tuple(data)


def near(actual, expected):
    return all(abs(a - e) <= 10 for a, e in zip(actual, expected))


application = QApplication(sys.argv)
application.setQuitOnLastWindowClosed(False)
directory = Path(sys.argv[1])
directory.mkdir(exist_ok=False)
screens = sorted(application.screens(), key=lambda screen: screen != application.primaryScreen())
assert len(screens) >= 2 and screens[0].devicePixelRatio() != screens[1].devicePixelRatio(), "São necessários dois monitores com escalas diferentes."
backgrounds = []
window = RecorderWindow(QSettings(str(directory / "teste.ini"), QSettings.Format.IniFormat))
window.folder = directory
window.mic.setChecked(False)
window.system.setChecked(False)
window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
window.move(850, 520)
window.show()

try:
    for screen, color in zip(screens, COLORS):
        if backgrounds:
            backgrounds[-1].close()
        background = Background(screen, color)
        backgrounds.append(background)
        QTest.qWait(250)
        device, bounds = monitor_geometry(screen)
        rect = wintypes.RECT()
        user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        user32.GetWindowRect(int(background.winId()), ctypes.byref(rect))
        print("Retângulo do fundo:", (rect.left, rect.top, rect.right, rect.bottom), flush=True)
        assert (rect.left, rect.top, rect.right, rect.bottom) == (bounds.x, bounds.y, bounds.x + bounds.width, bounds.y + bounds.height)
        index = window.monitor.findData(device)
        assert index >= 0
        window.monitor.setCurrentIndex(index)
        assert window.device == device
        click_choose_area(window)
        overlay = window.selector
        user32.GetWindowRect(int(overlay.winId()), ctypes.byref(rect))
        assert (rect.left, rect.top, rect.right, rect.bottom) == (bounds.x, bounds.y, bounds.x + bounds.width, bounds.y + bounds.height), "Seletor apareceu no monitor incorreto."
        drag(overlay, screen, bounds)
        first = overlay.physical_selection()
        assert overlay.size_label.text() == f"{first.width} × {first.height} pixels"
        QTest.keyClick(overlay, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        chosen = overlay.physical_selection()
        assert chosen.width > first.width and chosen.height == first.height, (first, chosen, application.focusWidget(), overlay.hasFocus())
        send_key(overlay, 0x0D)
        assert window.isVisible() and window.selector is None and window.region == chosen, (window.isVisible(), window.selector, window.region, chosen, window.status.text())
        assert "Área de " in window.capture_summary.text()
        print(f"{device} {screen.devicePixelRatio():.0%} Enter: {chosen}", flush=True)

        click_choose_area(window)
        overlay = window.selector
        send_key(overlay, 0x28)
        assert overlay.physical_selection() != chosen
        send_key(overlay, 0x1B)
        assert window.isVisible() and window.selector is None and window.region == chosen, (window.isVisible(), window.selector, window.region, chosen, window.status.text())
        print(f"{device} Esc: área anterior preservada", flush=True)

        # Check the reference background inside the chosen area before capture.
        ratio = screen.devicePixelRatio()
        image = screen.grabWindow(0, X + 45, Y + 43, 5, 5).toImage()
        assert near(image.pixelColor(2, 2).getRgb()[:3], MARKER), "O fundo de teste está encoberto."
        image = screen.grabWindow(0, X + 12, Y + 12, 5, 5).toImage()
        assert near(image.pixelColor(2, 2).getRgb()[:3], color), (screen.name(), image.pixelColor(2, 2).getRgb())
        before = window.clip
        window.action.click()
        wait_for(lambda: window.started is not None, "O FFmpeg não iniciou.")
        QTest.qWait(1000)
        window.bar.stop.click()
        wait_for(lambda: window.state == "ready" and window.clip != before, "O vídeo não foi publicado.")
        clip = window.clip
        info = subprocess.run([find_ffmpeg(), "-hide_banner", "-i", str(clip)], capture_output=True).stderr
        expected_size = f"{chosen.width + chosen.width % 2}x{chosen.height + chosen.height % 2}"
        assert re.search(rb"Video:.*" + expected_size.encode(), info), info
        assert near(read_pixel(clip, round(70 * ratio), round(60 * ratio)), MARKER)
        actual = read_pixel(clip, round(12 * ratio), round(12 * ratio))
        assert near(actual, color), (screen.name(), actual, color)
        print(f"{device} MP4: {expected_size}, fundo e marcador conferidos, {clip.name}", flush=True)

    window.full_screen.click()
    assert window.region is None
    click_choose_area(window)
    send_key(window.selector, 0x1B)
    assert window.region is None and window.isVisible()
finally:
    window.stop.set()
    window.hotkeys.close()
    window.executor.shutdown(wait=True)
    for background in backgrounds:
        background.close()
