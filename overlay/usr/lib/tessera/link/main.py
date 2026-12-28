"""Link: use this PC with a phone and a Mac."""
import json, os, secrets, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import quote
from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drop

HERE = Path(__file__).parent
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tessera"
UNIT = "tessera-airplay.service"


def sh(*c, **k): return subprocess.run(c, capture_output=True, text=True, timeout=k.pop("timeout", 20), **k)


def pin():
    """A code of our own, so only people who can see this screen can mirror to it."""
    f = CONF / "airplay.env"
    if not f.exists():
        CONF.mkdir(parents=True, exist_ok=True); f.touch(0o600); f.write_text(f"PIN={secrets.randbelow(9000) + 1000}\n")
    return f.read_text().strip().removeprefix("PIN=")


def unescape(s):
    """avahi-browse writes odd characters as \\ddd."""
    out, i = bytearray(), 0
    while i < len(s):
        if s[i] == "\\" and s[i + 1:i + 4].isdigit(): out.append(int(s[i + 1:i + 4]) & 255); i += 4
        elif s[i] == "\\" and i + 1 < len(s): out += s[i + 1].encode(); i += 2
        else: out += s[i].encode(); i += 1
    return out.decode(errors="replace")


def computers(text, me):
    """Name and address of each computer sharing files, from avahi-browse's output."""
    found = {}
    for line in text.splitlines():
        p = line.split(";")
        if len(p) > 7 and p[0] == "=" and p[6].endswith(".local") and p[6].lower() != me.lower() + ".local":
            found[p[6]] = unescape(p[3])
    return [{"host": h, "name": n} for h, n in sorted(found.items(), key=lambda x: x[1].lower())]


class Backend(QObject):
    changed = Signal(); said = Signal(str); _done = Signal(object)

    def __init__(self):
        super().__init__(); self._done.connect(lambda f: f()); self._busy, self._macs, self._looking = "", [], False
        try: self.on = json.loads((CONF / "link.json").read_text())
        except (OSError, ValueError): self.on = {}
        self.on["airplay"] = sh("systemctl", "--user", "is-active", UNIT).stdout.strip() == "active"
        self.phone, self.link, self.arrived, self.note = None, "", [], ""
        self.idle = QTimer(self, interval=30000); self.idle.timeout.connect(lambda: self.phone and time.monotonic() - self.phone.seen > 900 and self.phoneStop())
        self.look()

    # --- phone: only reachable while its code is on the screen
    @Slot()
    def phoneStart(self):
        if self.phone: return
        def f():
            if not self.on.get("phone"):
                if e := self.root("phone-on"): return e
                self.on["phone"] = True
            a = drop.my_address()
            if not a: return "This PC isn't on Wi-Fi or a home network yet."
            d = sh("xdg-user-dir", "DOWNLOAD").stdout.strip()
            if not d or Path(d) == Path.home(): d = Path.home() / "Downloads"        # what it answers before the folders are set up
            try: self.phone = drop.Drop(Path(d) / "From phone", lambda p: self._done.emit(lambda: self.came(p)), lambda t: self._done.emit(lambda: self.wrote(t)))
            except OSError: return "Something else is using the phone connection. Close other Link windows and try again."
            self.link, self.arrived, self.note = self.phone.url(a), [], ""; self._done.emit(self.idle.start)
        self.job("phone", f)

    @Slot()
    def phoneStop(self):
        if self.phone: p, self.phone, self.link = self.phone, None, ""; threading.Thread(target=p.close, daemon=True).start(); self.idle.stop(); self.changed.emit()

    def came(self, p): self.arrived = [str(p)] + self.arrived[:19]; self.changed.emit()
    def wrote(self, t): self.note = t; self.changed.emit()

    @Slot("QVariantList")
    def phoneOffer(self, urls):
        if self.phone: self.phone.offer([QUrl(u).toLocalFile() for u in urls]); self.changed.emit()

    @Slot(str)
    def phoneText(self, t):
        if self.phone: self.phone.text = t[:drop.MAX_TEXT]

    @Slot()
    def phoneCopy(self): QApplication.clipboard().setText(self.note)

    @Slot()
    def phoneFolder(self):
        if self.arrived: subprocess.Popen(["dolphin", str(Path(self.arrived[0]).parent)], start_new_session=True)

    phoneLink = Property(str, lambda s: s.link, notify=changed)
    phoneGot = Property("QStringList", lambda s: [Path(p).name for p in s.arrived], notify=changed)
    phoneNote = Property(str, lambda s: s.note, notify=changed)
    phoneOffers = Property("QStringList", lambda s: [p.name for p in s.phone.files.values()] if s.phone else [], notify=changed)

    def job(self, name, f):
        if self._busy: return
        self._busy = name; self.changed.emit()
        def go():
            try: err = f()
            except (OSError, subprocess.SubprocessError) as e: err = f"That didn't work: {e}"
            def end():
                self._busy = ""; CONF.mkdir(parents=True, exist_ok=True); (CONF / "link.json").write_text(json.dumps(self.on)); self.changed.emit(); err and self.said.emit(err)
            self._done.emit(end)
        threading.Thread(target=go, daemon=True).start()

    def root(self, verb, **k):
        r = sh("pkexec", str(HERE / "link-root"), verb, timeout=600, **k)
        return "" if r.returncode == 0 else "Nothing was changed, because it wasn't approved." if r.returncode in (126, 127) else (r.stdout.strip().splitlines() or ["That didn't work."])[-1]

    @Slot(str, bool)
    def turn(self, what, on):
        if what not in ("airplay", "devices", "keyboard", "share"): return
        def f():
            if e := self.root(f"{what}-{'on' if on else 'off'}"): return e
            if what == "airplay":
                pin(); r = sh("systemctl", "--user", "enable" if on else "disable", "--now", UNIT)
                if r.returncode: return "AirPlay couldn't start."
            self.on[what] = on
        self.job(what, f)

    @Slot(str)
    def share(self, password):
        def f():
            if len(password) < 8: return "Use at least 8 characters."
            if e := self.root("share-on", input=password + "\n"): return e
            self.on["share"] = True
        self.job("share", f)

    @Slot()
    def look(self):
        if self._looking: return
        self._looking = True; self.changed.emit()
        def go():
            try: m = computers(sh("avahi-browse", "-rtp", "_smb._tcp", timeout=12).stdout, os.uname().nodename)
            except (OSError, subprocess.SubprocessError): m = []
            def end(): self._macs, self._looking = m, False; self.changed.emit()
            self._done.emit(end)
        threading.Thread(target=go, daemon=True).start()

    @Slot(str)
    def files(self, host): subprocess.Popen(["dolphin", "smb://" + quote(host) + "/"], start_new_session=True)

    @Slot(str)
    def start(self, what):
        if what in ("kdeconnect-app", "deskflow"): subprocess.Popen([what], start_new_session=True)

    busy = Property(str, lambda s: s._busy, notify=changed)
    looking = Property(bool, lambda s: s._looking, notify=changed)
    macs = Property("QVariantList", lambda s: s._macs, notify=changed)
    state = Property("QVariantMap", lambda s: s.on, notify=changed)
    code = Property(str, lambda s: pin() if s.on.get("airplay") else "", notify=changed)
    host = Property(str, lambda s: os.uname().nodename + ".local", constant=True)
    user = Property(str, lambda s: os.environ.get("USER", ""), constant=True)


if __name__ == "__main__":
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    app = QApplication(sys.argv); app.setApplicationName("tessera-link"); app.setApplicationDisplayName("Link"); app.setDesktopFileName("tessera-link"); app.setWindowIcon(QIcon.fromTheme("tessera-link"))
    engine = QQmlApplicationEngine(); backend = Backend(); engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(HERE / "Main.qml")))
    if not engine.rootObjects(): sys.exit(1)
    rc = app.exec(); backend.phoneStop(); del engine; sys.exit(rc)
