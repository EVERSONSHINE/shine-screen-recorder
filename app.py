import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QMimeData, QSettings, QSignalBlocker, QStandardPaths, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QMenu,
                               QMessageBox, QProgressBar, QPushButton, QStyle, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

from recorder import capture_segment, export_session
from region_selector import RegionSelector, monitor_geometry
from windows_controls import GlobalHotkeys, exclude_from_capture


class RecordingBar(QWidget):
    def __init__(self, pause, stop):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAccessibleName("Controles de gravação")
        layout = QHBoxLayout(self)
        self.indicator = QLabel()
        self.indicator.setMinimumWidth(184)
        self.indicator.setText('Gravando · 00:00:00')
        self.pause = QPushButton("Pausar")
        self.stop = QPushButton("Parar")
        self.pause.clicked.connect(pause)
        self.stop.clicked.connect(stop)
        for widget in (self.indicator, self.pause, self.stop):
            layout.addWidget(widget)

    def position(self):
        bounds = QApplication.primaryScreen().availableGeometry()
        self.move(bounds.right() - self.width() - 16, bounds.top() + 16)


class RecorderWindow(QWidget):
    segment_status = Signal(str)
    export_progress = Signal(str, object)

    def __init__(self, settings=None):
        super().__init__()
        self.setWindowTitle("Shine Screen Recorder")
        app_icon = QIcon(str(Path(__file__).resolve().parent / "assets" / "shine-recorder.ico"))
        if app_icon.isNull():
            app_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay)
        self.setWindowIcon(app_icon)
        self.setMinimumWidth(400)
        self.folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation))
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.state = "ready"
        self.countdown = 0
        self.elapsed = 0.0
        self.started = None
        self.stop = threading.Event()
        self.clip = None
        self.pending_export = None
        self.settings = settings if settings is not None else QSettings("Shine", "ShineScreenRecorder")
        self.device = self.settings.value("capture/monitor", "", str)
        self.monitors = {}
        self.region = None
        self.selector = None
        self.bar = RecordingBar(self.pause_resume, self.toggle)
        self.tray = QSystemTrayIcon(app_icon, self)
        self.menu = QMenu(self)
        self.tray_pause = self.menu.addAction("Pausar", self.pause_resume)
        self.tray_stop = self.menu.addAction("Parar", self.toggle)
        self.tray.setContextMenu(self.menu)
        self.hotkeys = GlobalHotkeys(QApplication.instance(), self.toggle, self.pause_resume)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)
        monitor_label = QLabel("&Monitor")
        self.monitor = QComboBox()
        self.monitor.setAccessibleName("Monitor de gravação")
        monitor_label.setBuddy(self.monitor)
        layout.addWidget(monitor_label)
        layout.addWidget(self.monitor)
        self.choose_area = QPushButton("Escolher área…")
        self.choose_area.clicked.connect(self.open_selector)
        self.full_screen = QPushButton("Usar tela inteira")
        self.full_screen.clicked.connect(self.clear_area)
        capture_actions = QHBoxLayout()
        capture_actions.addWidget(self.choose_area)
        capture_actions.addWidget(self.full_screen)
        layout.addLayout(capture_actions)
        self.capture_summary = QLabel()
        self.capture_summary.setWordWrap(True)
        layout.addWidget(self.capture_summary)
        self.folder_label = QLabel()
        self.folder_label.setText(f"Salvar em {self.folder}")
        layout.addWidget(self.folder_label)
        self.mic = QCheckBox("Microfone")
        self.system = QCheckBox("Som do computador")
        for box in (self.mic, self.system):
            box.setChecked(True)
            layout.addWidget(box)
        self.status = QLabel("Pronto para gravar")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.hide()
        layout.addWidget(self.progress)
        self.action = QPushButton("Gravar")
        self.action.clicked.connect(self.toggle)
        layout.addWidget(self.action)
        self.open_clip = QPushButton("Abrir vídeo")
        self.open_clip.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.clip))))
        self.copy_clip = QPushButton("Copiar arquivo")
        self.copy_clip.clicked.connect(self.copy_file)
        self.open_folder = QPushButton("Abrir pasta")
        self.open_folder.clicked.connect(lambda: self.show_folder(self.clip.parent))
        self.retry = QPushButton("Tentar exportar novamente")
        self.retry.clicked.connect(self.retry_export)
        self.open_recovery = QPushButton("Abrir pasta de recuperação")
        self.open_recovery.clicked.connect(lambda: self.show_folder(self.pending_export[0][0].parent))
        for button in (self.open_clip, self.open_folder, self.copy_clip, self.retry, self.open_recovery):
            layout.addWidget(button)
            button.hide()
        shortcuts = QLabel("Ctrl+Shift+R grava ou para · Ctrl+Shift+P pausa ou retoma")
        if self.hotkeys.failed:
            shortcuts.setText("Atalhos indisponíveis: " + ", ".join(self.hotkeys.failed))
        shortcuts.setWordWrap(True)
        layout.addWidget(shortcuts)
        self.timer = QTimer(self, interval=150)
        self.timer.timeout.connect(self.poll)
        self.countdown_timer = QTimer(self, interval=1000)
        self.countdown_timer.timeout.connect(self.tick)
        self.segment_status.connect(self.on_segment_status)
        self.export_progress.connect(self.show_progress)
        app = QApplication.instance()
        for screen in app.screens():
            self.watch_screen(screen)
        app.screenAdded.connect(self.watch_screen)
        app.screenAdded.connect(self.refresh_monitors)
        app.screenRemoved.connect(self.refresh_monitors)
        self.monitor.currentIndexChanged.connect(self.on_monitor_changed)
        self.refresh_monitors()

    def watch_screen(self, screen):
        screen.geometryChanged.connect(self.refresh_monitors)

    def refresh_monitors(self):
        if self.selector is not None:
            self.selector.finish(None)
        app = QApplication.instance()
        primary = app.primaryScreen()
        previous = self.monitors.get(self.device)
        screens = sorted(app.screens(), key=lambda screen: screen != primary)
        self.monitors = {}
        with QSignalBlocker(self.monitor):
            self.monitor.clear()
            for index, screen in enumerate(screens, 1):
                try:
                    device, bounds = monitor_geometry(screen)
                except OSError:
                    continue
                label = "Tela principal" if screen == primary else f"Monitor {index}"
                model = screen.model().strip()
                if model:
                    label += f" ({model})"
                self.monitors[device] = (screen, bounds)
                self.monitor.addItem(f"{label} · {bounds.width} × {bounds.height}", device)
            missing = bool(self.device) and self.device not in self.monitors
            if missing or not self.device:
                self.device = self.monitor.itemData(0) if self.monitor.count() else ""
            self.monitor.setCurrentIndex(self.monitor.findData(self.device))
        changed = previous is not None and previous != self.monitors.get(self.device)
        if missing or changed:
            self.region = None
            if self.state == "countdown":
                self.countdown_timer.stop()
                self.reset("A configuração de monitores mudou. Revise o destino antes de gravar.")
            elif self.state in ("recording", "pausing", "paused"):
                self.warnings.append("A gravação foi encerrada porque o monitor mudou.")
                self.toggle()
            elif self.state == "ready":
                self.status.setText("Monitor indisponível. Confira o novo destino." if missing else
                                    "O monitor mudou. Escolha a área novamente.")
        self.refresh_target()

    def on_monitor_changed(self):
        self.device = self.monitor.currentData() or ""
        self.settings.setValue("capture/monitor", self.device)
        self.region = None
        self.status.setText("Pronto para gravar")
        self.refresh_target()

    def refresh_target(self):
        area = self.region
        self.capture_summary.setText(f"Área de {area.width} × {area.height} pixels · Cursor visível · 30 FPS"
                                     if area else "Tela inteira do monitor selecionado · Cursor visível · 30 FPS")
        available = self.state == "ready" and self.device in self.monitors
        self.monitor.setEnabled(self.state == "ready")
        self.choose_area.setEnabled(available)
        self.full_screen.setEnabled(available and area is not None)
        if self.state == "ready":
            self.action.setEnabled(available)

    def clear_area(self):
        self.region = None
        self.refresh_target()

    def open_selector(self):
        if self.state != "ready" or self.device not in self.monitors:
            return
        screen, bounds = self.monitors[self.device]
        self.selector = RegionSelector(screen, bounds, self.region)
        self.selector.finished.connect(self.on_selection_finished)
        self.state = "selecting"
        try:
            self.selector.present()
        except OSError as error:
            self.selector.finish(None)
            self.status.setText(str(error))
            return
        self.hide()

    def on_selection_finished(self, area):
        self.selector = None
        if area is not None:
            self.region = area
        self.reset("Área selecionada." if area is not None else "Seleção cancelada.")
        self.raise_()
        self.activateWindow()
        self.choose_area.setFocus()



    def toggle(self):
        if self.state == "ready" and self.device in self.monitors:
            self.state = "countdown"
            self.refresh_target()
            self.countdown = 3
            self.action.setText("Cancelar")
            self.status.setText("Iniciando em 3…")
            for control in (self.mic, self.system, self.open_clip, self.open_folder, self.copy_clip,
                            self.retry, self.open_recovery):
                control.setEnabled(False)
            self.countdown_timer.start()
        elif self.state == "countdown":
            self.countdown_timer.stop()
            self.reset("Gravação cancelada")
        elif self.state in ("recording", "pausing", "paused"):
            self.state = "stopping"
            self.freeze_timer()
            self.stop.set()
            self.update_controls()
            if self.future is None:
                self.publish()

    def tick(self):
        self.countdown -= 1
        if self.countdown:
            self.status.setText(f"Iniciando em {self.countdown}…")
            return
        self.countdown_timer.stop()
        self.start_recording()

    def start_recording(self):
        self.capture_source = self.region or self.monitors[self.device][1]
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self.work = Path(tempfile.mkdtemp(prefix="shine-sessao-", dir=self.folder))
        except OSError as error:
            self.reset(f"Não foi possível abrir a pasta Vídeos. {error}")
            return
        self.output = self.folder / datetime.now().strftime("Gravacao_%Y%m%d_%H%M%S_%f.mp4")
        self.parts = []
        self.warnings = []
        self.elapsed = 0.0
        self.started = None
        self.inputs = tuple(name for name, box in (("Microfone", self.mic), ("Sistema", self.system))
                            if box.isChecked())
        self.bar.indicator.setText("Abrindo captura…")
        self.bar.adjustSize()
        self.bar.setFixedSize(self.bar.size())
        self.bar.position()
        self.bar_allowed = exclude_from_capture(self.bar)
        if self.bar_allowed:
            self.bar.show()
        elif QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
            self.warnings.append("A barra foi substituída pelos controles da bandeja para ficar fora do vídeo.")
        else:
            self.work.rmdir()
            self.reset("O Windows não conseguiu ocultar a barra e a bandeja está indisponível.")
            return
        self.hide()
        self.start_segment()
        self.timer.start()

    def start_segment(self):
        self.state = "recording"
        self.stop = threading.Event()
        part = self.work / f"trecho-{len(self.parts):04d}"
        self.future = self.executor.submit(capture_segment, part, self.stop, self.inputs,
                                           source=self.capture_source, status=self.segment_status.emit)
        self.update_controls()

    def on_segment_status(self, status):
        if status == "Gravando" and self.state == "recording":
            self.started = time.monotonic()
            self.update_controls()

    def freeze_timer(self):
        if self.started is not None:
            self.elapsed += time.monotonic() - self.started
            self.started = None

    def pause_resume(self):
        if self.state == "recording" and self.started is not None:
            self.state = "pausing"
            self.freeze_timer()
            self.stop.set()
        elif self.state == "paused":
            self.start_segment()
        self.update_controls()

    def update_controls(self):
        names = {"recording": "Gravando" if self.started is not None else "Abrindo captura…",
                 "pausing": "Pausando…", "paused": "Pausado", "stopping": "Finalizando…",
                 "publishing": "Finalizando…"}
        if self.state not in names:
            return
        elapsed = self.elapsed + (time.monotonic() - self.started if self.started is not None else 0)
        seconds = int(elapsed)
        stamp = f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"
        label = f"{names[self.state]} · {stamp}"
        self.bar.indicator.setText(label)
        self.tray.setToolTip(label)
        for pause in (self.bar.pause, self.tray_pause):
            pause.setText("Retomar" if self.state == "paused" else "Pausar")
            pause.setEnabled(self.state == "paused" or self.started is not None)
        for stop in (self.bar.stop, self.tray_stop):
            stop.setEnabled(self.state in ("recording", "pausing", "paused"))

    def poll(self):
        self.update_controls()
        if self.future is None or not self.future.done():
            return
        future, self.future = self.future, None
        try:
            if self.state == "publishing":
                self.clip = future.result()
                if self.pending_export == self.export_job:
                    self.pending_export = None
                warnings = self.export_job[2]
                self.reset("Vídeo salvo." + (" " + " ".join(warnings) if warnings else ""))
                self.open_folder.show()
                self.open_clip.show()
                self.copy_clip.show()
                return
            path, warnings = future.result()
            self.parts.append(path)
            self.warnings.extend(warnings)
            if self.state == "pausing":
                self.state = "paused"
                self.update_controls()
            else:
                self.publish()
        except Exception as error:
            if self.state == "publishing":
                self.pending_export = self.export_job
                recovery = self.pending_export[0][0].parent
                self.reset(f"A exportação falhou. A gravação está preservada em {recovery}. "
                           "Confira o espaço livre e as permissões da pasta de destino. "
                           "Para ver detalhes, abra exportacao.log na pasta do trecho que falhou.")
                self.status.setToolTip(str(error))
                return
            if self.work.exists() and not any(self.work.iterdir()):
                self.work.rmdir()
            detail = f" Partes recuperáveis em {self.work}." if self.work.exists() else ""
            self.reset("A gravação falhou.")
            QMessageBox.critical(self, "Falha na gravação", f"{error}{detail}")

    def publish(self):
        self.begin_export((tuple(self.parts), self.output, tuple(self.warnings)))

    def begin_export(self, job):
        self.export_job = job
        parts, output, _ = job
        self.state = "publishing"
        self.bar.hide()
        self.tray.hide()
        self.action.setEnabled(False)
        self.refresh_target()
        for widget in (self.mic, self.system, self.open_clip, self.open_folder, self.copy_clip,
                       self.retry, self.open_recovery):
            widget.setEnabled(False)
        self.show_progress("Preparando exportação", None)
        self.show()
        self.future = self.executor.submit(export_session, parts, output, self.export_progress.emit)
        self.timer.start()

    def show_progress(self, stage, percentage):
        if self.state != "publishing":
            return
        self.status.setText(stage + "…")
        self.progress.setAccessibleName(stage)
        self.progress.setRange(0, 0 if percentage is None else 100)
        if percentage is not None:
            self.progress.setValue(percentage)
        self.progress.show()

    def retry_export(self):
        if self.state == "ready" and self.pending_export is not None:
            self.begin_export(self.pending_export)

    def show_folder(self, path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
            self.status.setText(f"Não foi possível abrir a pasta. Caminho: {path}")

    def reset(self, message):
        self.state = "ready"
        self.timer.stop()
        self.bar.hide()
        self.tray.hide()
        self.progress.hide()
        self.status.setToolTip("")
        self.status.setText(message)
        self.retry.setVisible(self.pending_export is not None)
        self.open_recovery.setVisible(self.pending_export is not None)
        self.action.setText("Gravar")
        self.refresh_target()
        for widget in (self.mic, self.system, self.open_clip, self.open_folder, self.copy_clip,
                       self.retry, self.open_recovery):
            widget.setEnabled(True)
        self.show()

    def copy_file(self):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.clip))])
        QApplication.clipboard().setMimeData(mime)
        self.status.setText("Arquivo copiado.")

    def closeEvent(self, event):
        if self.state in ("ready", "countdown"):
            self.countdown_timer.stop()
            self.hotkeys.close()
            self.executor.shutdown(wait=False)
            event.accept()
        else:
            self.toggle()
            event.ignore()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = RecorderWindow()
    window.show()
    sys.exit(app.exec())
