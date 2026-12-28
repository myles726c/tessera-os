"""Vortex: the agent that lives on the Tessera desktop."""
import json, os, sys, threading, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/usr/lib/tessera"]
from PySide6.QtCore import QObject, Property, QPointF, QTimer, Signal, Slot, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine
from PySide6.QtWidgets import QApplication
import desk
from gi.repository import Gio, GLib
import brain, intents, tools, voice
from tessera_ai import core

API = """<node><interface name="org.tessera.Agent">
<method name="Windows"><arg type="s" direction="in"/></method><method name="Cursor"><arg type="d" direction="in"/><arg type="d" direction="in"/></method>
<method name="Summon"/><method name="Talk"/><method name="Hush"/><method name="Stop"/><method name="Hide"/></interface></node>"""
SETTINGS = desk.CONF / "agent.json"


class Agent(QObject):
    changed = Signal()
    _ui = Signal(object)          # runs a function on the window thread

    def __init__(self):
        super().__init__()
        self._ui.connect(lambda f: f())
        try: self.conf = {"brain": "local", "home": None, **json.loads(SETTINGS.read_text())}
        except (OSError, ValueError): self.conf = {"brain": "local", "home": None}
        self.v = dict(shown=True, open=False, busy=False, waiting=False, canAllow=False, pointing=False, small=False, asleep=False, listening=False, needVoice=False, level=0.0, getting=0.0, heard="", question="", detail="", label="", reply="", last="",
                      fileList=[], area=[0, 0, 1440, 900], spot=QPointF(1300, 760), target=QPointF(0, 0))
        self.locked = False
        self.history, self.tools, self.ok, self.gate = [], tools.Tools(self), False, threading.Event()
        self.aim, self.cursor, self.seen = None, None, threading.Event()
        self.ear, self.spoken = voice.Ear(lambda v: self.later(lambda: self.v["listening"] and self.set(level=v))), False
        self.rest = QTimer(self, singleShot=True, interval=60000); self.rest.timeout.connect(lambda: self.set(asleep=True)); self.rest.start()
        self.unpoint = QTimer(self, singleShot=True, interval=9000); self.unpoint.timeout.connect(lambda: self.set(pointing=False))
        self.settle = QTimer(self, singleShot=True, interval=700); self.settle.timeout.connect(self.place)

    def set(self, **k):
        k = {a: b for a, b in k.items() if self.v[a] != b}
        if k: self.v.update(k); self.changed.emit()

    def later(self, f): self._ui.emit(f)

    # --- what the window manager tells us
    def windows(self, text):
        try: s = json.loads(text); s["windows"], s["area"][3]
        except (ValueError, KeyError, IndexError, TypeError): return
        ws = s["windows"] = [w for w in s["windows"] if w.get("pid") != os.getpid()]
        if s.get("activePid") == os.getpid():      # while my card has the keyboard, "this window" is the one under it
            s["active"] = ""
            if up := [w for w in ws if not w["min"]]: up[-1]["active"] = True
        self.tools.state = s
        f = self.tools.front(); now = f and (f["id"], f["box"], f["title"])
        if self.v["pointing"] and now != self.shownfor: self.set(pointing=False)     # what it pointed at has moved
        self.set(area=s["area"], shown=not any(w["active"] and w["full"] for w in s["windows"]) and not getattr(self, "away", False))
        self.settle.start()

    def place(self):
        """Rests beside the window being used, never on top of it when there is room; otherwise small, in the corner."""
        if self.v["open"] or self.v["busy"]: return
        x, y, w, h = self.v["area"]; r = 84; front = self.tools.front(); small = False
        if self.conf["home"]: sx, sy = x + w * self.conf["home"][0], y + h * self.conf["home"][1]
        else: sx, sy = x + w - r, y + h - r
        inside = lambda px, py, b: b[0] - r < px < b[0] + b[2] + r and b[1] - r < py < b[1] + b[3] + r
        if front and not front["min"] and inside(sx, sy, front["box"]):
            bx, by, bw, bh = front["box"]; cy = max(y + r, min(y + h - r, by + bh - r))
            if x + w - (bx + bw) >= 2 * r: sx, sy = bx + bw + r, cy
            elif bx - x >= 2 * r: sx, sy = bx - r, cy
            else: small = True; sx, sy = max(sx, x + w - 58) if not self.conf["home"] else sx, sy
        self.set(spot=QPointF(max(x + 50, min(x + w - 50, sx)), max(y + 50, min(y + h - 50, sy))), small=small)

    def cursor_at(self, x, y):
        self.cursor = (x, y); aim = self.aim
        if self.v["busy"] and aim and abs(x - aim[0]) + abs(y - aim[1]) > 40:
            self.aim = None; self.stop("You moved the mouse, so I let go.")
        self.seen.set()

    # --- called from the working thread
    def approve(self, question, detail):
        self.gate.clear(); self.ok = False
        self.later(lambda: (self.set(waiting=True, open=True, question=question, detail=detail, canAllow=False), QTimer.singleShot(700, lambda: self.set(canAllow=True))))
        while not self.gate.wait(.1):
            if self.tools.halt.is_set(): break
        self.later(lambda: self.set(waiting=False, question="", detail=""))
        return self.ok and not self.tools.halt.is_set()

    def where(self):
        """Asks KWin where the mouse is. Called from the working thread."""
        self.seen.clear()
        self.tools.kwin.run('callDBus("org.tessera.Agent","/Agent","org.tessera.Agent","Cursor",workspace.cursorPos.x+.001,workspace.cursorPos.y+.001);')
        if not self.seen.wait(1): raise desk.DeskError("I lost track of the mouse, so I stopped.")
        return tuple(round(v) for v in self.cursor)

    def doing(self, tool, el): pass
    def moved(self, at): self.aim = at
    def files(self, hits): self.later(lambda: self.set(fileList=hits[:6]))

    def point(self, el):
        x, y, w, h = el["box"]; f = self.tools.front(); self.shownfor = f and (f["id"], f["box"], f["title"])
        self.later(lambda: (self.set(target=QPointF(x + w / 2, y + h / 2), label=el["name"][:40], pointing=True), self.unpoint.start()))

    # --- voice
    @Slot()
    def talk(self):
        if self.v["busy"] or self.v["waiting"] or self.v["listening"] or self.locked: return
        self.away = False
        if not voice.ready(): return self.set(open=True, shown=True, needVoice=True, reply="", fileList=[])
        self.ear.start(); self.set(listening=True, shown=True, level=0.0, heard="", reply="", needVoice=False, pointing=False, asleep=False, fileList=[])
        self.enough = QTimer(self, singleShot=True, interval=voice.LONGEST * 1000); self.enough.timeout.connect(self.hush); self.enough.start()

    @Slot()
    def hush(self):
        if not self.v["listening"]: return
        self.enough.stop(); self.set(listening=False, level=0.0, busy=True)
        def go():
            t = err = ""
            try:
                if self.ear.stop() < .45: err = "Keep holding while you speak, then let go."
                else: t = self.ear.text()
            except desk.DeskError as e: err = str(e)
            except Exception as e: err = "I couldn't listen just now."; print(f"{type(e).__name__}: {e}", file=sys.stderr)
            def end():
                self.set(busy=False)
                if t and not self.locked: self.set(heard=t); self.submit(t, True)
                elif err: self.set(reply=err, open=True)
            self.later(end)
        threading.Thread(target=go, daemon=True).start()

    @Slot()
    def getVoice(self):
        if self.v["getting"]: return
        self.set(getting=.001)
        def go():
            err = ""
            try: voice.download(lambda p: self.later(lambda: self.set(getting=max(.001, round(p, 2)))))
            except core.AIError as e: err = str(e)
            self.later(lambda: self.set(getting=0.0, needVoice=bool(err), reply=err or "Ready! Hold Meta+Z, or press and hold the vortex, and speak. Let go when you're done."))
        threading.Thread(target=go, daemon=True).start()

    # --- requests
    def lock(self, on):
        """A locked PC does nothing, and forgets what was on the card."""
        self.locked = on
        if on:
            if self.v["listening"]: self.ear.stop(); self.set(listening=False)
            self.stop("The screen locked, so I stopped."); self.set(open=False, pointing=False, reply="", fileList=[])

    @Slot(str)
    def submit(self, text, spoken=False):
        self.spoken = spoken
        if self.v["busy"] or self.locked or not text.strip(): return
        self.tools.halt.clear(); self.tools.request = text; self.aim = None
        self.set(busy=True, reply="", fileList=[], needVoice=False, heard=text if spoken else "", last=text, pointing=False, asleep=False)
        threading.Thread(target=self.work, args=(text.strip(),), daemon=True).start()

    def work(self, text):
        t, quiet, out = self.tools, False, ""
        try:
            steps = intents.parse(text)
            if steps:
                for i, (tool, a) in enumerate(steps):
                    if tool == "stop": break
                    if i: time.sleep(1.2 if steps[i - 1][0] == "open" else .15)     # let a new window appear
                    # A misheard word must not press Delete, so spoken clicks and typing get the careful treatment.
                    out = t.run(tool, a, direct=not (self.spoken and tool in ("click", "type_text", "press_key")))
                    out = out if isinstance(out, str) else "Done."
                quiet = len(out) < 60 and steps[-1][0] in ("open", "window", "system", "web_search", "scroll", "press_key", "type_text", "click", "stop") or out.startswith("It's here")     # the pointer says it all; the card would cover it
            else:
                self.history.append({"role": "user", "content": text})
                self.watch_cursor(True)
                go = brain.claude if self.conf["brain"] == "claude" else brain.local
                out = go(self.history, t, lambda s: self.later(lambda: self.set(reply=s)), t.halt.is_set)
                self.history.append({"role": "assistant", "content": out}); self.history = self.history[-12:]
        except (desk.DeskError, core.AIError) as e: out, quiet = str(e), False
        except GLib.Error as e: out, quiet = "The desktop didn't answer. Please try again.", False; print(e, file=sys.stderr)
        except Exception as e: out, quiet = "Something went wrong, so I stopped.", False; print(f"{type(e).__name__}: {e}", file=sys.stderr)
        self.watch_cursor(False)
        if self.history and self.history[-1]["role"] == "user": self.history.pop()
        def done():
            why = getattr(self, "why", ""); self.why = ""
            self.set(busy=False, reply=why or out, open=not quiet or bool(why))      # an answer always shows, also after speaking with the card closed
            self.rest.start(); self.settle.start()
        self.later(done)

    def watch_cursor(self, on):
        """Follows the mouse only while a task runs, to notice the person taking over."""
        try:
            if on: t = desk.RUN; t.mkdir(mode=0o700, exist_ok=True); f = t / "cursor.js"; f.write_text(CURSOR); self.tools.kwin.fresh(f, "cursor")
            elif (n := desk.RUN / "cursor.name").exists(): self.tools.kwin.unload(n.read_text()); n.unlink()
        except (GLib.Error, desk.DeskError): pass

    @Slot()
    def stop(self, why="Stopped."):
        if self.v["busy"]: self.why = why; self.tools.halt.set(); self.gate.set()

    @Slot(bool)
    def answer(self, yes):
        if self.v["waiting"] and (not yes or self.v["canAllow"]): self.ok = yes; self.gate.set()

    @Slot(str, result=QObject)
    def monitor(self, name):
        s = next((s for s in QApplication.screens() if s.name() == name), None)
        # Without this the QML engine believes it owns the monitor, deletes it when it tidies up, and the agent crashes.
        if s: QQmlEngine.setObjectOwnership(s, QQmlEngine.ObjectOwnership.CppOwnership)
        return s

    # --- the card
    @Slot()
    def toggle(self):
        self.away = False
        if self.v["busy"]: return self.set(open=True)
        if not self.v["open"]: self.rest.start()
        self.set(open=not self.v["open"], shown=True, asleep=False, fileList=[], reply="" if not self.v["open"] else self.v["reply"]); self.settle.start()

    @Slot(float, float)
    def dropped(self, dx, dy):
        x, y, w, h = self.v["area"]; p = self.v["spot"]; nx, ny = max(x + 50, min(x + w - 50, p.x() + dx)), max(y + 50, min(y + h - 50, p.y() + dy))
        self.conf["home"] = [round((nx - x) / w, 3), round((ny - y) / h, 3)]; self.save(); self.set(spot=QPointF(nx, ny))

    @Slot()
    def hideFor(self): self.away = True; self.set(shown=False, open=False)

    @Slot(str)
    def openFile(self, p):
        if p in self.v["fileList"]: self.set(open=False); self.submit_tool("open", {"target": p})

    def submit_tool(self, tool, a):
        self.tools.halt.clear(); self.set(busy=True)
        def go():
            try: out = self.tools.run(tool, a, direct=True)
            except Exception as e: out = str(e)
            self.later(lambda: self.set(busy=False, reply=out))
        threading.Thread(target=go, daemon=True).start()

    @Slot(str)
    def setBrain(self, b):
        if b in ("local", "claude"): self.conf["brain"] = b; self.save(); self.changed.emit()

    def save(self): SETTINGS.parent.mkdir(parents=True, exist_ok=True); SETTINGS.write_text(json.dumps(self.conf))

    brain = Property(str, lambda s: s.conf["brain"], notify=changed)
    hasClaude = Property(bool, lambda s: bool(brain.claude_path()), notify=changed)
    for _n, _t in dict(shown=bool, open=bool, busy=bool, waiting=bool, canAllow=bool, pointing=bool, small=bool, asleep=bool, listening=bool, needVoice=bool, level=float, getting=float, heard=str, question=str, detail=str, label=str, reply=str, last=str).items():
        locals()[_n] = Property(_t, lambda s, n=_n: s.v[n], notify=changed)
    fileList = Property("QStringList", lambda s: s.v["fileList"], notify=changed)
    area = Property("QVariantList", lambda s: s.v["area"], notify=changed)
    spot = Property(QPointF, lambda s: s.v["spot"], notify=changed)
    target = Property(QPointF, lambda s: s.v["target"], notify=changed)


CURSOR = """const t = new QTimer(); t.singleShot = true; t.interval = 50;
t.timeout.connect(() => callDBus("org.tessera.Agent", "/Agent", "org.tessera.Agent", "Cursor", workspace.cursorPos.x + .001, workspace.cursorPos.y + .001));
workspace.cursorPosChanged.connect(() => { if (!t.active) t.start(); });"""


def hold_key(b, agent):
    """Meta+Z, held down. A normal shortcut only says it was pressed, so this also listens for the release."""
    acc = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel"); act = ["tessera-agent", "talk", "Vortex", "Hold to talk"]
    try:
        desk.call(*acc, "doRegister", GLib.Variant("(as)", (act,)))
        for flags in (8, 2):       # 8 records the default; 2 sets it now, keeping any key the person chose instead
            desk.call(*acc, "setShortcut", GLib.Variant("(asaiu)", (act, [0x10000000 | ord("Z")], flags)))
        path = desk.call(*acc, "getComponent", GLib.Variant("(s)", (act[0],))).unpack()[0]
    except GLib.Error as e: return print("hold to talk:", e, file=sys.stderr)
    for sig, f in (("globalShortcutPressed", agent.talk), ("globalShortcutReleased", agent.hush)):
        b.signal_subscribe("org.kde.kglobalaccel", "org.kde.kglobalaccel.Component", sig, path, None, 0, lambda c, s, p, i, n, a, f=f: a.unpack()[1] == "talk" and f())


def serve(agent):
    def on(conn, sender, path, iface, method, args, inv):
        a = args.unpack()
        if method in ("Windows", "Cursor"):       # only the window manager may describe the screen
            if sender != owner[0]: return inv.return_value(None)
            agent.windows(a[0]) if method == "Windows" else agent.cursor_at(*a)
        elif agent.locked: pass
        elif method == "Summon": agent.stop() if agent.v["busy"] else agent.toggle()     # the same keys call it and stop it
        elif method == "Stop": agent.stop() if agent.v["busy"] else agent.set(open=False, pointing=False)
        elif method == "Talk": agent.talk()
        elif method == "Hush": agent.hush()
        elif method == "Hide": agent.hideFor()
        inv.return_value(None)
    owner = [""]
    def saver():
        try: return desk.call("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "GetNameOwner", GLib.Variant("(s)", ("org.freedesktop.ScreenSaver",))).unpack()[0]
        except GLib.Error: return None
    def kwin(_c, _n, who): owner[0] = who; agent.tools.kwin.watch()
    b = desk.bus()
    b.register_object("/Agent", Gio.DBusNodeInfo.new_for_xml(API).interfaces[0], on, None, None)
    r = desk.call("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "RequestName", GLib.Variant("(su)", ("org.tessera.Agent", 4))).unpack()[0]
    if r != 1: sys.exit("The agent is already running.")
    b.signal_subscribe(None, "org.freedesktop.ScreenSaver", "ActiveChanged", None, None, 0,
                       lambda c, sender, *a: sender == saver() and agent.lock(a[3].unpack()[0]))
    hold_key(b, agent)
    try:       # ask apps to describe their buttons, which is how the agent finds things
        desk.call("org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties", "Set", GLib.Variant("(ssv)", ("org.a11y.Status", "IsEnabled", GLib.Variant("b", True))))
    except GLib.Error: pass
    Gio.bus_watch_name_on_connection(b, "org.kde.KWin", 0, kwin, None)


if __name__ == "__main__":
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QApplication(sys.argv)
    app.setApplicationName("tessera-agent"); app.setDesktopFileName("tessera-agent"); app.setWindowIcon(QIcon.fromTheme("tessera-ai")); app.setQuitOnLastWindowClosed(False)
    agent = Agent(); engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("agent", agent)
    engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Agent.qml")))
    if not engine.rootObjects(): sys.exit(1)
    serve(agent)
    rc = app.exec(); del engine; sys.exit(rc)
