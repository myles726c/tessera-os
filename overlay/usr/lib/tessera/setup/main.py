"""Tessera Setup: first-run welcome and one-click tools."""
import json, os, subprocess, sys
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl, QProcess
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).parent
STAMP = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tessera-setup-done"
LIVE = "boot=casper" in Path("/proc/cmdline").read_text()


def has_nvidia():
    for d in Path("/sys/bus/pci/devices").glob("*"):
        try:
            if (d / "vendor").read_text().strip() == "0x10de" and (d / "class").read_text().startswith("0x03"):
                return True
        except OSError:
            pass
    return False


class Backend(QObject):
    changed = Signal()
    log = Signal(str)
    done = Signal(str, bool)

    def __init__(self):
        super().__init__()
        self._active = ""
        self._nvidia = has_nvidia()
        self._items = json.loads((HERE / "tools.json").read_text())
        self._p = QProcess(self)
        self._p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._p.readyRead.connect(lambda: self.log.emit(bytes(self._p.readAll()).decode(errors="replace")))
        self._p.finished.connect(lambda code, status: self._finish(code == 0))
        self._p.errorOccurred.connect(lambda e: e == QProcess.ProcessError.FailedToStart and self._finish(False))

    def _tools(self):
        return [dict(t, installed=Path(t["check"]).expanduser().exists()) for t in self._items
                if t.get("needs") != "nvidia" or self._nvidia]

    tools = Property("QVariantList", _tools, notify=changed)
    active = Property(str, lambda s: s._active, notify=changed)
    live = Property(bool, lambda s: LIVE, constant=True)

    @Slot(str)
    def install(self, tid):
        t = next((t for t in self._items if t["id"] == tid), None)
        if self._active or not t:
            return
        self._active = tid
        self.changed.emit()
        if t["root"]:
            self._p.start("pkexec", [str(HERE / "install-root"), tid])
        else:
            self._p.start(str(HERE / "install-user"), [tid])

    def _finish(self, ok):
        name = next(t["name"] for t in self._items if t["id"] == self._active)
        self._active = ""
        self.changed.emit()
        self.done.emit(name, ok)

    @Slot(str)
    def look(self, which):
        if which in ("cyan", "violet", "ember"):
            subprocess.Popen(["tessera-glow", which])

    @Slot(str)
    def background(self, which):
        if which in ("glass", "horizon", "solid"):
            subprocess.Popen(["tessera-background", which])

    @Slot()
    def openAI(self):
        subprocess.Popen(["tessera-ai"], start_new_session=True)

    @Slot()
    def openBackup(self):
        subprocess.Popen(["tessera-backup"], start_new_session=True)

    @Slot()
    def installOS(self):
        subprocess.Popen(["tessera-install"], start_new_session=True)
        QApplication.quit()


if __name__ == "__main__":
    if "--first-run" in sys.argv:
        if not LIVE:
            if STAMP.exists():
                sys.exit(0)
            STAMP.parent.mkdir(parents=True, exist_ok=True)
            STAMP.touch()
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    app = QApplication(sys.argv)
    app.setApplicationName("tessera-setup")
    app.setApplicationDisplayName("Tessera Setup")
    app.setDesktopFileName("tessera-setup")
    app.setWindowIcon(QIcon.fromTheme("tessera-setup"))
    engine = QQmlApplicationEngine()
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(HERE / "Main.qml")))
    if not engine.rootObjects():
        sys.exit(1)
    rc = app.exec()
    del engine
    sys.exit(rc)
