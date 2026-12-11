import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.RegisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
user32.SetWindowDisplayAffinity.argtypes = (wintypes.HWND, wintypes.DWORD)
user32.GetWindowDisplayAffinity.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))

EXCLUDE_FROM_CAPTURE = 0x11


def exclude_from_capture(widget):
    hwnd = int(widget.winId())
    actual = wintypes.DWORD()
    return bool(user32.SetWindowDisplayAffinity(hwnd, EXCLUDE_FROM_CAPTURE)
                and user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(actual))
                and actual.value == EXCLUDE_FROM_CAPTURE)


class GlobalHotkeys(QAbstractNativeEventFilter):
    def __init__(self, application, toggle, pause):
        super().__init__()
        self.application = application
        self.callbacks = {}
        self.failed = []
        for key_id, label, key, callback in (
            (1, "Ctrl+Shift+R", "R", toggle),
            (2, "Ctrl+Shift+P", "P", pause),
        ):
            if user32.RegisterHotKey(None, key_id, 0x4006, ord(key)):
                self.callbacks[key_id] = callback
            else:
                self.failed.append(label)
        application.installNativeEventFilter(self)

    def nativeEventFilter(self, event_type, message):
        if event_type not in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            return False, 0
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == 0x0312 and msg.wParam in self.callbacks:
            QTimer.singleShot(0, self.callbacks[msg.wParam])
            return True, 0
        return False, 0

    def close(self):
        self.application.removeNativeEventFilter(self)
        for key_id in self.callbacks:
            user32.UnregisterHotKey(None, key_id)
        self.callbacks.clear()
