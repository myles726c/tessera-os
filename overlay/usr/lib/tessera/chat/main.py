"""Tessera AI: chat window for the model running on this PC."""
import os, sys, threading
sys.path.insert(0, "/usr/lib/tessera")
from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication
from tessera_ai import core

SYSTEM = ("You are the assistant built into Tessera OS, a Linux system based on Ubuntu 26.04 with "
          "the KDE Plasma desktop, used mostly for programming. Answer in Markdown. Be clear and "
          "correct, and say so when you are not sure.")


class Backend(QObject):
    changed = Signal()
    piece = Signal(str)
    finished = Signal(str)            # error text, or "" when all went well
    progress = Signal(str, float)
    _pulled = Signal(str, str)

    def __init__(self):
        super().__init__()
        self._history, self._busy, self._pulling = [], False, ""
        self._stop = threading.Event()
        self._stop_pull = threading.Event()
        self._gen = 0
        self.finished.connect(self._done)
        self._pulled.connect(self._pull_done)

    pullFailed = Signal(str)

    def _models(self):
        have, cur, rec = core.installed(), core.current(), core.recommended()["id"]
        cat = core.catalog()
        out = [dict(m, installed=m["id"] in have, current=m["id"] == cur, recommended=m["id"] == rec)
               for m in cat]
        for mid in sorted(set(have) - {m["id"] for m in cat}):
            out.append(dict(id=mid, name=mid, note="Added by you.", size_gb=0, ram_gb=0,
                            installed=True, current=mid == cur, recommended=False))
        return out

    models = Property("QVariantList", _models, notify=changed)
    current = Property(str, lambda s: next((m["name"] for m in s._models() if m["current"]), ""), notify=changed)
    busy = Property(bool, lambda s: s._busy, notify=changed)
    pulling = Property(str, lambda s: s._pulling, notify=changed)

    @Slot(str)
    def send(self, text):
        if self._busy or not text.strip():
            return
        self._history.append({"role": "user", "content": text})
        self._busy = True
        self._stop = stop = threading.Event()
        self.changed.emit()
        msgs = [{"role": "system", "content": SYSTEM}] + self._history[-16:]

        def work():
            out, err = [], ""
            try:
                for t in core.chat(msgs, stop.is_set):
                    out.append(t)
                    self.piece.emit(t)
            except core.AIError as e:
                err = str(e)
            except Exception as e:      # never leave the window stuck on "busy"
                err = f"Something went wrong: {e}"
            if out:
                self._history.append({"role": "assistant", "content": "".join(out)})
            else:
                self._history.pop()     # keep turns alternating
            self.finished.emit(err)
        threading.Thread(target=work, daemon=True).start()

    @Slot(str)
    def _done(self, _):
        self._busy = False
        self.changed.emit()

    @Slot()
    def stop(self):
        self._stop.set()

    @Slot()
    def clear(self):
        if not self._busy:
            self._history = []

    @Slot(str)
    def pull(self, mid):
        if self._pulling:
            return
        self._pulling = mid
        self._stop_pull.clear()
        self.changed.emit()

        def work():
            err = ""
            try:
                core.pull(mid, lambda d, t: self.progress.emit(mid, d / t), self._stop_pull.is_set)
            except core.AIError as e:
                err = str(e)
            except Exception as e:
                err = f"Something went wrong: {e}"
            self._pulled.emit(mid, err)
        threading.Thread(target=work, daemon=True).start()

    @Slot(str, str)
    def _pull_done(self, _mid, err):
        self._pulling = ""
        self.changed.emit()
        if err:
            self.pullFailed.emit(err)

    @Slot()
    def cancelPull(self):
        self._stop_pull.set()

    @Slot(str)
    def use(self, mid):
        try:
            core.use(mid)
        except core.AIError as e:
            self.pullFailed.emit(str(e))
        self.changed.emit()

    @Slot(str)
    def copy(self, text):
        QApplication.clipboard().setText(text)


if __name__ == "__main__":
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    app = QApplication(sys.argv)
    app.setApplicationName("tessera-ai")
    app.setApplicationDisplayName("Tessera AI")
    app.setDesktopFileName("tessera-chat")
    app.setWindowIcon(QIcon.fromTheme("tessera-ai"))
    engine = QQmlApplicationEngine()
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(__file__), "Main.qml")))
    if not engine.rootObjects():
        sys.exit(1)
    if shot := os.environ.get("TESSERA_SCREENSHOT"):   # used by the build tests
        from PySide6.QtCore import QTimer
        QTimer.singleShot(2500, lambda: (engine.rootObjects()[0].grabWindow().save(shot), app.quit()))
    rc = app.exec()
    del engine
    sys.exit(rc)
