"""Backup: the window."""
import os, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication
import core


def ago(t):
    m = int((time.time() - t) / 60)
    return "Just now" if m < 2 else f"{m} minutes ago" if m < 90 else f"{round(m / 60)} hours ago" if m < 2880 else f"{m // 1440} days ago"


class Backend(QObject):
    changed = Signal(); said = Signal(str); _ui = Signal(object)

    def __init__(self):
        super().__init__(); self._ui.connect(lambda f: f()); self._busy, self._part, self._drives = "", 0.0, []
        t = QTimer(self, interval=4000); t.timeout.connect(self.look); t.start(); self.look()

    def look(self):
        if self._busy: return
        def go():
            try: d = core.drives()
            except (OSError, ValueError): d = []
            def end():
                self._drives = [{**x, "text": f"{x['name']}  ({x['size'] / 1e9:.0f} GB)"} for x in d]; self.changed.emit()
            self._ui.emit(end)
        threading.Thread(target=go, daemon=True).start()

    def job(self, name, f, then=lambda r: None):
        if self._busy: return
        self._busy, self._part = name, 0.0; self.changed.emit()
        def go():
            r = err = None
            try: r = f()
            except core.BackupError as e: err = str(e)
            except (OSError, subprocess.SubprocessError, ValueError) as e: err = f"That didn't work: {e}"
            def end():
                self._busy = ""; self.changed.emit(); self.said.emit(err) if err else then(r)
            self._ui.emit(end)
        threading.Thread(target=go, daemon=True).start()

    def part(self, p):
        if p - self._part > .004 or p >= 1: self._ui.emit(lambda: (setattr(self, "_part", p), self.changed.emit()))

    @Slot(str, str, str)
    def setUp(self, uuid, password, host): self.job("setup", lambda: core.set_up(uuid, password, host or None), lambda r: self.now())
    @Slot(str, result="QStringList")
    def others(self, uuid): return [h for h in core.found(uuid) if h != os.uname().nodename] if uuid else []
    @Slot()
    def now(self): self.job("backup", lambda: core.run(self.part))
    @Slot()
    def browse(self): self.job("browse", core.browse, lambda at: subprocess.Popen(["dolphin", str(at)], start_new_session=True))
    @Slot()
    def restore(self): self.job("restore", lambda: core.restore_all(self.part), lambda to: (self.said.emit(f"Everything is back, in the folder “{to.name}”."), subprocess.Popen(["dolphin", str(to)], start_new_session=True)))
    @Slot()
    def change(self): core.close(); core.SETTINGS.unlink(missing_ok=True); self.look(); self.changed.emit()

    def _status(self):
        l = core.last()
        if self._busy == "backup": return "Backing up your files…"
        if not l.get("at"): return "No backup yet"
        return "Last backup: " + ago(l["at"]).lower()

    ready = Property(bool, lambda s: bool(core.settings()), notify=changed)
    busy = Property(str, lambda s: s._busy, notify=changed)
    done = Property(float, lambda s: s._part, notify=changed)
    drives = Property("QVariantList", lambda s: s._drives, notify=changed)
    status = Property(str, lambda s: s._status(), notify=changed)
    good = Property(bool, lambda s: bool(core.last().get("at")) and time.time() - core.last()["at"] < 3 * 86400, notify=changed)
    trouble = Property(str, lambda s: core.last().get("error", ""), notify=changed)
    drive = Property(str, lambda s: core.settings().get("name", ""), notify=changed)
    plugged = Property(bool, lambda s: any(d["uuid"] == core.settings().get("uuid") for d in s._drives), notify=changed)


if __name__ == "__main__":
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    app = QApplication(sys.argv); app.setApplicationName("tessera-backup"); app.setApplicationDisplayName("Backup"); app.setDesktopFileName("tessera-backup"); app.setWindowIcon(QIcon.fromTheme("tessera-backup"))
    engine = QQmlApplicationEngine(); backend = Backend(); engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Main.qml")))
    if not engine.rootObjects(): sys.exit(1)
    rc = app.exec(); core.close(); del engine; sys.exit(rc)
