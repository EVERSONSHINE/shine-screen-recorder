import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QRegion
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from capture_geometry import CaptureRect
from windows_controls import user32


class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD),
                ("device", wintypes.WCHAR * 32)]


user32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MonitorInfo))
user32.GetMonitorInfoW.restype = wintypes.BOOL


def monitor_geometry(screen):
    origin = screen.geometry().topLeft()
    handle = user32.MonitorFromPoint(wintypes.POINT(origin.x() + 1, origin.y() + 1), 0)
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    if not handle or not user32.GetMonitorInfoW(handle, ctypes.byref(info)):
        raise OSError("O monitor não está disponível.")
    bounds = info.monitor
    return info.device, CaptureRect(bounds.left, bounds.top, bounds.right - bounds.left,
                                    bounds.bottom - bounds.top)


user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, wintypes.UINT)
user32.SetWindowPos.restype = wintypes.BOOL


def cover_monitor(widget, bounds):
    widget.show()
    if not user32.SetWindowPos(int(widget.winId()), wintypes.HWND(-1), bounds.x, bounds.y,
                               bounds.width, bounds.height, 0x0010):
        widget.hide()
        raise OSError("Não foi possível abrir o seletor no monitor escolhido.")


class RegionSelector(QWidget):
    finished = Signal(object)

    def __init__(self, screen, bounds, initial=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("Escolher área de gravação")
        self.setAccessibleName("Escolher área de gravação")
        self.setAccessibleDescription("Use as setas para mover e Shift mais setas para redimensionar. "
                                      "Enter confirma e Esc cancela.")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.bounds = bounds
        self.selection = QRect()
        self.anchor = None
        self.original = QRect()
        self.completed = False

        self.panel = QFrame(self)
        self.panel.setAutoFillBackground(True)
        self.panel.setBackgroundRole(QPalette.ColorRole.Window)
        self.panel.setFrameShape(QFrame.Shape.StyledPanel)
        self.panel.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.addWidget(QLabel("Arraste para escolher a área", self.panel))
        layout.addWidget(QLabel("Setas movem · Shift + setas redimensionam · Enter confirma · Esc cancela",
                               self.panel))
        self.size_label = QLabel("Nenhuma área selecionada", self.panel)
        layout.addWidget(self.size_label)
        self.panel.adjustSize()
        self.panel.move(16, 16)

        self.winId()
        self.windowHandle().setScreen(screen)
        self.setGeometry(screen.geometry())
        if initial is not None:
            width, height = self.width(), self.height()
            left = round((initial.x - bounds.x) * width / bounds.width)
            top = round((initial.y - bounds.y) * height / bounds.height)
            right = round((initial.x + initial.width - bounds.x) * width / bounds.width)
            bottom = round((initial.y + initial.height - bounds.y) * height / bounds.height)
            self.set_selection(QRect(left, top, right - left, bottom - top))

    def present(self):
        cover_monitor(self, self.bounds)
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def physical_selection(self):
        rect = self.selection
        if rect.width() < 2 or rect.height() < 2:
            return None
        return self.bounds.map_selection(rect.x(), rect.y(), rect.width(), rect.height(),
                                         self.width(), self.height())

    def set_selection(self, rect):
        self.selection = rect.intersected(self.rect())
        pixels = self.physical_selection()
        self.size_label.setText(f"{pixels.width} × {pixels.height} pixels" if pixels else
                                "Nenhuma área selecionada")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))
        painter.setClipRegion(QRegion(self.rect()).subtracted(QRegion(self.selection)))
        painter.fillRect(self.rect(), QColor(0, 0, 0, 144))
        painter.setClipping(False)
        if not self.selection.isEmpty():
            outline = self.selection.adjusted(0, 0, -1, -1)
            painter.setPen(QPen(QColor("#121212"), 3))
            painter.drawRect(outline)
            painter.setPen(QPen(QColor("#ffffff"), 1))
            painter.drawRect(outline)

    def cursor_position(self, event):
        point = event.position().toPoint()
        return QPoint(max(0, min(self.width() - 1, point.x())),
                      max(0, min(self.height() - 1, point.y())))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.anchor = self.cursor_position(event)
            self.original = QRect(self.selection)
            self.set_selection(QRect(self.anchor, QSize(1, 1)))

    def mouseMoveEvent(self, event):
        if self.anchor is not None:
            self.set_selection(QRect(self.anchor, self.cursor_position(event)).normalized())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.anchor is not None:
            self.mouseMoveEvent(event)
            self.anchor = None
            if self.physical_selection() is None:
                self.set_selection(self.original)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.finish(None)
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            pixels = self.physical_selection()
            if pixels:
                self.finish(pixels)
            return
        direction = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                     Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}.get(key)
        if direction is None:
            super().keyPressEvent(event)
            return
        box = QRect(self.selection)
        if box.isEmpty():
            box = QRect(0, 0, self.width() // 2, self.height() // 2)
            box.moveCenter(self.rect().center())
        dx, dy = direction
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            box.setWidth(min(self.width() - box.x(), max(2, box.width() + dx * 8)))
            box.setHeight(min(self.height() - box.y(), max(2, box.height() + dy * 8)))
        else:
            box.moveTo(max(0, min(self.width() - box.width(), box.x() + dx * 8)),
                       max(0, min(self.height() - box.height(), box.y() + dy * 8)))
        self.set_selection(box)

    def finish(self, selection):
        self.completed = True
        self.hide()
        self.finished.emit(selection)
        self.deleteLater()

    def closeEvent(self, event):
        if not self.completed:
            self.finish(None)
        event.accept()
