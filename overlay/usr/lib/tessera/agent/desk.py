"""Sees and works the desktop: windows through KWin, buttons and text through the accessibility tree,
mouse and keyboard through the desktop portal (which asks the person once and can be switched off in Settings)."""
import json, os, queue, re, secrets, threading, time
from pathlib import Path
import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib

RUN = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "tessera-agent"
HERE = Path(__file__).parent
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tessera"


class DeskError(Exception):
    """A problem worth telling the person about."""


def bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def call(dest, path, iface, method, args=None, reply=None, timeout=3000):
    return bus().call_sync(dest, path, iface, method, args, GLib.VariantType(reply) if reply else None, 0, timeout, None)


# --- windows -----------------------------------------------------------------------------------------------
class Kwin:
    """Small scripts run inside KWin: the supported way to list and move windows on Wayland."""
    def load(self, path, name):
        s = lambda m, a=None, r=None: call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", m, a, r)
        n = s("loadScript", GLib.Variant("(ss)", (str(path), name)), "(i)").unpack()[0]
        if n < 0:
            raise DeskError("The window manager did not accept the request.")
        # Not /Scripting/Script<n>.run: KWin reuses those numbers, so that can start someone else's script.
        s("start", None)

    def fresh(self, path, kind):
        """Loads a script under a new name each time: KWin removes old ones late, and would drop a reused name with them."""
        RUN.mkdir(mode=0o700, exist_ok=True); note = RUN / f"{kind}.name"
        if note.exists():
            self.unload(note.read_text())
        name = f"tessera-agent-{kind}-{secrets.token_hex(4)}"; self.load(path, name); note.write_text(name)

    def watch(self):
        self.fresh(HERE / "watch.js", "watch")

    def unload(self, name):
        call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "unloadScript", GLib.Variant("(s)", (name,)))

    def run(self, js):
        RUN.mkdir(mode=0o700, exist_ok=True)
        name = "tessera-agent-" + secrets.token_hex(4); f = RUN / f"{name}.js"; f.write_text(js)
        def tidy():                              # KWin starts scripts a moment later, so clean up afterwards
            f.unlink(missing_ok=True)
            try: self.unload(name)
            except GLib.Error: pass
        t = threading.Timer(4, tidy); t.daemon = True; t.start()
        self.load(f, name)

    ACTIONS = {
        "activate": "w.minimized=false; workspace.activeWindow=w;", "close": "w.closeWindow();", "minimize": "w.minimized=true;",
        "maximize": "w.setMaximize(true,true);", "fullscreen": "w.fullScreen=!w.fullScreen;",
        "left": "w.setMaximize(false,false); w.frameGeometry={x:a.x,y:a.y,width:Math.floor(a.width/2),height:a.height};",
        "right": "w.setMaximize(false,false); w.frameGeometry={x:a.x+Math.ceil(a.width/2),y:a.y,width:Math.floor(a.width/2),height:a.height};"}

    def act(self, action, wid):
        self.run("const w=workspace.windowList().find(w=>String(w.internalId)===%s); if(w){const a=workspace.clientArea(KWin.MaximizeArea,w); %s}"
                 % (json.dumps(wid), self.ACTIONS[action]))


# --- what is on the screen -----------------------------------------------------------------------------------
CLICKABLE = {"button", "push button", "push button menu", "toggle button", "check box", "radio button", "menu item", "menu", "page tab", "link", "combo box",
             "list item", "tree item", "table cell", "icon", "check menu item", "radio menu item", "switch"}
FIELDS = {"text", "entry", "password text", "spin button", "paragraph", "document web", "terminal", "editbar"}
READ = {"heading", "label", "static", "paragraph", "status bar", "notification", "alert"}


class Screen:
    """Finds buttons, links and fields by name. Reads only the front window, with a time limit, so it stays quick."""
    BUDGET, MOST = 0.7, 2500

    def __init__(self):
        Atspi.init(); Atspi.set_timeout(400, 1500); self.found = {}

    def _app(self, pid):
        d = Atspi.get_desktop(0)
        for i in range(d.get_child_count()):
            try:
                a = d.get_child_at_index(i)
                if a and a.get_process_id() == pid:
                    return a
            except GLib.Error:
                continue

    def read(self, win):
        """win: a window from KWin. Returns elements with an id, role, name and place on the screen."""
        self.found = {}
        app = self._app(win["pid"]) if win else None
        if not app:
            return []
        end, out, seen = time.monotonic() + self.BUDGET, [], 0
        tops = [app.get_child_at_index(i) for i in range(app.get_child_count())]
        tops = [t for t in tops if t]
        named = [t for t in tops if (t.get_name() or "") and (t.get_name() in win["title"] or win["title"] in t.get_name())]
        todo = [(t, 0) for t in (named or tops)]
        ox, oy, bw, bh = win["inner"]
        while todo and time.monotonic() < end and seen < self.MOST:
            node, depth = todo.pop(0); seen += 1
            try:
                st = node.get_state_set()
                if depth and not st.contains(Atspi.StateType.SHOWING):
                    continue
                role = node.get_role_name()
                if role in CLICKABLE or role in FIELDS or role in READ:
                    c = node.get_component_iface(); r = c and c.get_extents(Atspi.CoordType.WINDOW)
                    name = re.sub(r"\s+", " ", node.get_name() or node.get_description() or "").strip()[:120]
                    if r and r.width > 1 and r.height > 1 and -5 <= r.x < bw + 5 and -5 <= r.y < bh + 5:
                        e = {"id": len(out) + 1, "role": role, "name": name, "box": [ox + r.x, oy + r.y, r.width, r.height],
                             "password": role == "password text", "focused": st.contains(Atspi.StateType.FOCUSED)}
                        if st.contains(Atspi.StateType.CHECKED):
                            e["on"] = True
                        if not st.contains(Atspi.StateType.ENABLED) and not st.contains(Atspi.StateType.SENSITIVE):
                            e["off"] = True
                        if role in FIELDS and not e["password"]:
                            t = node.get_text_iface()
                            if t and (n := Atspi.Text.get_character_count(t)):
                                e["text"] = Atspi.Text.get_text(t, 0, min(n, 400)).replace("\ufffc", " ").strip()
                        if name or e.get("text") or role not in READ:
                            self.found[e["id"]] = node; out.append(e)
                if role == "password text":
                    continue
                for i in range(min(node.get_child_count(), 300)):
                    if ch := node.get_child_at_index(i):
                        todo.append((ch, depth + 1))
            except GLib.Error:
                continue
        return out

    def press(self, eid):
        """Uses the button's own action: instant, and the real mouse stays where it is."""
        try:
            a = self.found[eid].get_action_iface()
            for i in range(a.get_n_actions() if a else 0):
                if Atspi.Action.get_action_name(a, i).lower() in ("press", "click", "jump", "activate", "toggle", "open", "showmenu", "do default"):
                    return bool(Atspi.Action.do_action(a, i))
        except (GLib.Error, KeyError):
            pass
        return False

    def focus(self, eid):
        try:
            c = self.found[eid].get_component_iface(); return bool(c and c.grab_focus())
        except (GLib.Error, KeyError):
            return False


def best(elements, text, clickable=True):
    """The element whose name fits best, or None when nothing is close."""
    want = re.sub(r"\W+", " ", text.lower()).strip(); score, pick = 0, None
    if not want:
        return None
    for e in elements:
        have = re.sub(r"\W+", " ", (e["name"] or "").lower()).strip()
        if not have or e.get("off"):
            continue
        words = set(want.split()); s = 0
        if have == want: s = 100
        elif have.startswith(want): s = 80
        elif re.search(rf"\b{re.escape(want)}\b", have): s = 65
        elif words <= set(have.split()): s = 55
        s -= min(20, abs(len(have) - len(want)) / 4)
        s += 12 if e["role"] in CLICKABLE else 6 if e["role"] in FIELDS else -15 if clickable else 0
        if s > max(score, 30): score, pick = s, e
    return pick


# --- mouse and keyboard -------------------------------------------------------------------------------------
SYMS = {"enter": 0xff0d, "tab": 0xff09, "escape": 0xff1b, "esc": 0xff1b, "backspace": 0xff08, "delete": 0xffff, "space": 0x20, "up": 0xff52, "down": 0xff54,
        "left": 0xff51, "right": 0xff53, "home": 0xff50, "end": 0xff57, "pageup": 0xff55, "pagedown": 0xff56, "insert": 0xff63, "plus": 0x2b, "minus": 0x2d,
        "ctrl": 0xffe3, "alt": 0xffe9, "shift": 0xffe1, "meta": 0xffeb, **{f"f{i}": 0xffbd + i for i in range(1, 13)}}


def keysym(ch):
    c = ord(ch)
    return 0xff0d if ch == "\n" else 0xff09 if ch == "\t" else c if 0x20 <= c <= 0x7e or 0xa0 <= c <= 0xff else 0x01000000 + c


class Hands:
    """The desktop portal's remote control session. Nothing works until the person allows it in KDE's own dialog."""
    P = ("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")

    def __init__(self, where, stop, moved):
        """where(): the real cursor position, from KWin. stop(): True once the person pressed Stop.
        moved(x, y): where I left the mouse, or None while I am moving it."""
        self.session, self.where, self.stop, self.moved, self.lock, self.token = None, where, stop, moved, threading.Lock(), CONF / "agent-control"

    def _ask(self, iface, method, sig, args, opts, wait=120):
        """Portal calls answer later with a signal; this waits for it."""
        b, tok, box = bus(), "t" + secrets.token_hex(8), queue.Queue()
        path = f"/org/freedesktop/portal/desktop/request/{b.get_unique_name()[1:].replace('.', '_')}/{tok}"
        ctx = GLib.MainContext.new(); ctx.push_thread_default()
        try:
            sub = b.signal_subscribe(self.P[0], "org.freedesktop.portal.Request", "Response", path, None, 0, lambda *a: box.put(a[5].unpack()))
            opts = {**opts, "handle_token": GLib.Variant("s", tok)}
            b.call_sync(*self.P, iface, method, GLib.Variant(sig, (*args, opts)), None, 0, 10000, None)
            end = time.monotonic() + wait
            while box.empty() and time.monotonic() < end and not self.stop():
                ctx.iteration(False) or time.sleep(.01)
            if box.empty():                      # take the dialog away again
                try: call(self.P[0], path, "org.freedesktop.portal.Request", "Close")
                except GLib.Error: pass
            b.signal_unsubscribe(sub)
        finally:
            ctx.pop_thread_default()
        code, res = box.get_nowait() if not box.empty() else (2, {})
        if code:
            raise DeskError("I need permission to use the mouse and keyboard. Ask me again and press Allow.")
        return res

    def ready(self):
        with self.lock:
            if self.session:
                return
            rd = "org.freedesktop.portal.RemoteDesktop"
            try:
                call(*self.P, "org.freedesktop.host.portal.Registry", "Register", GLib.Variant("(sa{sv})", ("tessera-agent", {})))
            except GLib.Error:
                pass
            s = self._ask(rd, "CreateSession", "(a{sv})", (), {"session_handle_token": GLib.Variant("s", "s" + secrets.token_hex(8))})["session_handle"]
            o = {"types": GLib.Variant("u", 3), "persist_mode": GLib.Variant("u", 2)}
            if self.token.exists():
                o["restore_token"] = GLib.Variant("s", self.token.read_text().strip())
            self._ask(rd, "SelectDevices", "(oa{sv})", (s,), o)
            r = self._ask(rd, "Start", "(osa{sv})", (s, ""), {})
            if t := r.get("restore_token"):
                self.token.parent.mkdir(parents=True, exist_ok=True); self.token.touch(0o600); self.token.write_text(t)
            self.session = s
            bus().signal_subscribe(self.P[0], "org.freedesktop.portal.Session", "Closed", s, None, 0, lambda *a: setattr(self, "session", None))

    def _n(self, method, sig, *a):
        try:
            call(*self.P, "org.freedesktop.portal.RemoteDesktop", method, GLib.Variant("(oa{sv}" + sig + ")", (self.session, {}, *a)))
        except GLib.Error as e:
            self.session = None; raise DeskError("Mouse and keyboard control was switched off.") from e

    def move(self, x, y):
        self.ready()
        for i in range(3):
            cx, cy = self.where()
            if self.stop(): raise DeskError("Stopped.")
            if not i: self.moved(None)
            if abs(cx - x) <= 1 and abs(cy - y) <= 1: break
            self._n("NotifyPointerMotion", "dd", float(x - cx), float(y - cy)); time.sleep(.02)
        cx, cy = self.where()
        if abs(cx - x) > 3 or abs(cy - y) > 3: raise DeskError("I couldn't move the mouse there, so I didn't click.")
        self.moved((x, y))

    def click(self, x, y, button="left", double=False):
        self.move(x, y); time.sleep(.03); b = {"left": 272, "right": 273, "middle": 274}[button]
        for _ in range(2 if double else 1):
            self._n("NotifyPointerButton", "iu", b, 1); self._n("NotifyPointerButton", "iu", b, 0); time.sleep(.04)

    def scroll(self, direction, amount):
        self.ready()
        for _ in range(max(1, min(30, int(amount)))):
            self._n("NotifyPointerAxisDiscrete", "ui", 0, 1 if direction == "down" else -1); time.sleep(.012)

    def keys(self, combo):
        self.ready(); parts = combo.split("+"); syms = []
        for p in parts:
            if p not in SYMS and len(p) != 1:
                raise DeskError(f"I don't know the key “{p}”.")
            syms.append(SYMS.get(p) or keysym(p))
        done = []
        try:
            for s in syms: self._n("NotifyKeyboardKeysym", "iu", s, 1); done.append(s)
        finally:                                 # never leave Ctrl or Alt stuck down
            for s in reversed(done): self._n("NotifyKeyboardKeysym", "iu", s, 0)

    def type(self, text, stop=lambda: False):
        self.ready()
        for ch in text:
            if stop(): return
            s = keysym(ch); self._n("NotifyKeyboardKeysym", "iu", s, 1); self._n("NotifyKeyboardKeysym", "iu", s, 0); time.sleep(.004)

    def close(self):
        if self.session:
            try: call(self.P[0], self.session, "org.freedesktop.portal.Session", "Close")
            except GLib.Error: pass
            self.session = None
