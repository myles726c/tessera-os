"""What the agent can do. Every call goes through policy.check first, and is written to a small local log."""
import base64, difflib, json, os, re, subprocess, threading, time
from pathlib import Path
from urllib.parse import quote_plus
from gi.repository import Gio, GLib
import desk, intents, policy
from spec import SPEC

DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "tessera"
NAMES = {n for n, _, _ in SPEC}


def outside(*cmd, **k):
    """Starts a program on its own, not as part of the agent, so it doesn't inherit the agent's limits."""
    return subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "--slice=app.slice", *k.get("opts", []), "--", *cmd],
                          capture_output=True, text=True, timeout=k.get("timeout", 10))


class Tools:
    def __init__(self, ui):
        self.ui, self.kwin, self.screen, self.halt = ui, desk.Kwin(), None, threading.Event()
        self.hands = desk.Hands(ui.where, self.halt.is_set, ui.moved)
        self.state = {"windows": [], "active": "", "area": [0, 0, 0, 0]}
        self.elements, self.request = [], ""

    # --- helpers
    def front(self):
        return next((w for w in self.state["windows"] if w["active"]), None)

    def read(self):
        self.screen = self.screen or desk.Screen()
        self.elements = self.screen.read(self.front()); return self.elements

    def focused(self):
        """The field that would receive typing. Keeps the numbers a model already knows from look."""
        old = self.elements, self.screen and self.screen.found
        e = next((e for e in self.read() if e["focused"] and e["role"] in desk.FIELDS), None)
        if old[1]: self.elements, self.screen.found = old
        return e

    def target(self, a, clickable=True):
        if a.get("id") is not None:
            return next((e for e in self.elements if e["id"] == int(a["id"])), None)
        if a.get("text"):
            return desk.best(self.read(), str(a["text"]), clickable)
        if a.get("x") is not None:
            x, y = int(a["x"]), int(a["y"]); hit = [e for e in (self.elements or self.read()) if e["box"][0] <= x < e["box"][0] + e["box"][2] and e["box"][1] <= y < e["box"][1] + e["box"][3]]
            return min(hit, key=lambda e: e["box"][2] * e["box"][3], default=None)

    def find_window(self, title):
        t = title.lower().strip(); ws = [w for w in reversed(self.state["windows"])]
        return next((w for w in ws if t in w["cls"].lower()), None) or next((w for w in ws if t in w["title"].lower()), None)

    def log(self, tool, verdict, active):
        DATA.mkdir(parents=True, exist_ok=True); f = DATA / "agent-log.jsonl"
        if f.exists() and f.stat().st_size > 1_000_000:
            f.replace(f.with_suffix(".old"))
        new = not f.exists()
        with open(f, "a") as o:                  # what kind of action and where, never the text itself
            o.write(json.dumps({"at": time.strftime("%F %T"), "did": tool, "in": active, "answer": verdict}) + "\n")
        if new: f.chmod(0o600)

    # --- the only way in
    def run(self, tool, a, direct=False):
        if self.halt.is_set():
            raise desk.DeskError("Stopped.")
        if tool not in NAMES or not isinstance(a, dict):
            return "There is no such tool."
        el = None
        if tool == "click" or (tool == "type_text" and a.get("id") is not None):
            el = self.target(a)
            if tool == "click" and el is None and a.get("x") is None:
                return f"I can't see “{a.get('text') or a.get('id')}” in this window."
        elif tool in ("type_text", "press_key"):
            el = self.focused()
        win = self.front(); active = win["cls"] if win else self.state["active"]
        verdict, why = policy.check(tool, a, {"active": active, "element": el, "request": self.request, "direct": direct})
        if verdict == "ask":
            detail = str(a.get("command") or a.get("text") or a.get("target") or "")[:600]
            verdict = "ok" if self.ui.approve(why, detail) else "declined"
            now = self.front()                    # the window may have changed while we waited
            if verdict == "ok" and tool in ("click", "type_text", "press_key") and (now or {}).get("id") != (win or {}).get("id"):
                verdict, why = "no", "The window changed while I was waiting, so I didn't do it."
        self.log(tool, verdict, active)
        if self.halt.is_set():
            raise desk.DeskError("Stopped.")
        if verdict == "declined":
            return "The person said no. Do not try this another way."
        if verdict != "ok":
            return why
        self.ui.doing(tool, el)
        return getattr(self, "do_" + tool)(a, el)

    def aim_keys(self):
        """Typing must land in the window it was checked against, never in another one."""
        w = self.front()
        if not w: raise desk.DeskError("No window is open to type in.")
        self.kwin.act("activate", w["id"])
        for _ in range(20):
            time.sleep(.03)
            if self.state.get("activeId") == w["id"]: return
        raise desk.DeskError("I couldn't get to that window, so I didn't type anything.")

    # --- actions
    def do_look(self, a, el):
        w = self.front(); els = self.read()
        lines = [f"Front window: {w['title']} ({w['cls']})" if w else "No window is open.",
                 "Other windows: " + ("; ".join(f"{x['title']} ({x['cls']})" for x in self.state["windows"] if not x["active"])[:600] or "none")]
        for e in els[:140]:
            t = f" = {e['text'][:160]!r}" if e.get("text") and e["text"] != e["name"] else ""
            lines.append(f"[{e['id']}] {e['role']} {e['name']!r}{t}" + (" (on)" if e.get("on") else "") + (" (focused)" if e["focused"] else "") + (" (off)" if e.get("off") else "") + (" (password, hidden)" if e["password"] else ""))
        return "\n".join(lines)

    def do_screenshot(self, a, el):
        f = desk.RUN / "screen.png"; desk.RUN.mkdir(mode=0o700, exist_ok=True); f.unlink(missing_ok=True)
        subprocess.run(["spectacle", "-b", "-n", "-a", "-o", str(f)], capture_output=True, timeout=15)
        if not f.exists():
            return "The screenshot did not work."
        d = f.read_bytes(); f.unlink(); return {"png": base64.b64encode(d).decode()}

    def do_click(self, a, el):
        if el and a.get("button", "left") == "left" and not a.get("double") and self.screen.press(el["id"]):
            time.sleep(.12); return f"Pressed {el['name'] or el['role']}."
        x, y = (el["box"][0] + el["box"][2] // 2, el["box"][1] + el["box"][3] // 2) if el else (int(a["x"]), int(a["y"]))
        self.hands.click(x, y, a.get("button", "left"), bool(a.get("double"))); time.sleep(.12)
        return f"Clicked {el['name'] or el['role']}." if el else "Clicked."

    def do_type_text(self, a, el):
        if a.get("id") is not None:
            if not el: return "I can't see that field."
            if not self.screen.focus(el["id"]):
                self.do_click({}, el)
            time.sleep(.08)
        self.aim_keys(); self.hands.type(str(a["text"])[:5000], self.halt.is_set); return "Typed it."

    def do_press_key(self, a, el):
        self.aim_keys(); self.hands.keys(policy.norm_keys(a["keys"])); time.sleep(.1); return f"Pressed {a['keys']}."

    def do_scroll(self, a, el):
        if w := self.front():
            x, y, ww, h = w["inner"]; self.hands.move(x + ww // 2, y + h // 2)
        self.hands.scroll(a["direction"], a.get("amount") or 6); return "Scrolled."

    def do_open(self, a, el):
        t = str(a["target"]).strip()
        if t.lower() in intents.FOLDERS:
            p = {"home": Path.home(), "trash": "trash:/"}.get(t.lower())
            p = p or subprocess.run(["xdg-user-dir", {"downloads": "DOWNLOAD"}.get(t.lower(), t.upper())], capture_output=True, text=True).stdout.strip()
            if t.lower() != "home" and Path(str(p)) == Path.home() and (Path.home() / t.capitalize()).is_dir(): p = Path.home() / t.capitalize()
            return self.start(f"Opened {t.capitalize()}.", "dolphin", str(p))
        if "://" in t or t.startswith(("/", "~", ".")):
            if "://" not in t:
                t = os.path.expanduser(t)
                if not os.path.exists(t): return "That file isn't there."
            return self.start("Opened it.", "xdg-open", t)
        app = self.find_app(t)
        if not app: return f"I can't find an app called “{t}”."
        if (w := self.find_window(app.get_id().removesuffix(".desktop").split(".")[-1])) and not w["active"]:
            self.kwin.act("activate", w["id"]); return f"Switched to {app.get_name()}."
        return self.start(f"Opened {app.get_name()}.", "kstart", "--application", app.get_id().removesuffix(".desktop"))

    @staticmethod
    def start(said, *cmd): return said if outside(*cmd).returncode == 0 else "That didn't start."

    @staticmethod
    def find_app(q):
        q = q.lower().strip(); ranked = []
        also = {"browser": "firefox", "internet": "firefox", "chrome": "firefox", "files": "dolphin", "file manager": "dolphin", "finder": "dolphin", "terminal": "konsole", "text editor": "kate",
                "notes": "kate", "settings": "system settings", "system preferences": "system settings", "calculator": "kcalc", "app store": "discover", "store": "discover"}
        for a in Gio.AppInfo.get_all():
            if not a.should_show(): continue
            n = a.get_name().lower(); i = (a.get_id() or "").lower().removesuffix(".desktop")
            for want in filter(None, (q, also.get(q))):
                s = 100 if n == want else 90 if i.split(".")[-1] == want else 70 if n.startswith(want) else 50 if want in n.split() else 40 if len(want) > 3 and want in n else 0
                if s: ranked.append((s, -len(n), a.get_id(), a))
        if ranked: return max(ranked, key=lambda r: r[:3])[3]
        shown = {a.get_name().lower(): a for a in Gio.AppInfo.get_all() if a.should_show()}          # one letter off, as speech can be
        near = difflib.get_close_matches(q, shown, 1, .74); return shown[near[0]] if near else None

    def do_window(self, a, el):
        w = self.find_window(a["title"]) if a.get("title") else self.front()
        if a["action"] not in desk.Kwin.ACTIONS: return "I can't do that to a window."
        if not w:
            if a["action"] == "activate": return self.run("open", {"target": a["title"]})
            return "I can't find that window."
        self.kwin.act(a["action"], w["id"]); return "Done."

    def do_web_search(self, a, el):
        return self.start("Searching.", "xdg-open", "https://www.google.com/search?q=" + quote_plus(str(a["query"])[:300]))

    def do_find_files(self, a, el):
        r = subprocess.run(["timeout", "4", "fdfind", "-i", "-F", "--max-results", "12", "--", str(a["query"]), str(Path.home())], capture_output=True, text=True)
        hits = r.stdout.split("\n")[:-1]; self.ui.files(hits)
        return "\n".join(hits) or "I didn't find any files with that in the name."

    def do_point_at(self, a, el):
        e = self.target(a, False)
        if not e: return f"I can't see “{a.get('text') or a.get('id')}” in this window."
        self.ui.point(e); return f"It's here: {(e['name'] or e['role']).rstrip('.… ')}."

    def do_run_command(self, a, el):
        r = outside("bash", "-c", str(a["command"]), opts=["--pipe", "--wait", f"--working-directory={Path.home()}", "--property=RuntimeMaxSec=60"], timeout=70)
        return f"Exit code {r.returncode}\n" + (r.stdout + r.stderr)[-4000:]

    def do_system(self, a, el):
        act, v = str(a.get("action")), a.get("value"); sink = "@DEFAULT_AUDIO_SINK@"; sh = lambda *c: subprocess.run(c, capture_output=True, text=True, timeout=10)
        pct = lambda d: max(0, min(100, int(re.sub(r"\D", "", str(v)) or d))) if v is not None else d
        if act == "airplay_on" and not (desk.CONF / "airplay.env").exists():
            outside("tessera-link"); return "Turn AirPlay on once in Link, then I can switch it for you."
        if act in ("volume_up", "volume_down"): r = sh("wpctl", "set-volume", "-l", "1.0", sink, f"{pct(10)}%" + ("+" if act.endswith("up") else "-"))
        elif act == "volume_set": r = sh("wpctl", "set-volume", sink, f"{pct(50)}%")
        elif act in ("mute", "unmute"): r = sh("wpctl", "set-mute", sink, "1" if act == "mute" else "0")
        elif act.startswith("brightness"):
            d, p, i = "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
            try:
                now, top = (desk.call(d, p, i, m).unpack()[0] for m in ("brightness", "brightnessMax"))
                desk.call(d, p, i, "setBrightness", GLib.Variant("(i)", (max(top // 20, min(top, now + (top // 10) * (1 if act.endswith("up") else -1))),)))
            except GLib.Error: return "This screen's brightness can't be changed from here."
            return "Done."
        elif act in ("play_pause", "next", "previous"):
            names = [n for n in desk.call("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames").unpack()[0] if n.startswith("org.mpris.MediaPlayer2.")]
            for n in names[:3]: desk.call(n, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", {"play_pause": "PlayPause", "next": "Next", "previous": "Previous"}[act])
            return "Done." if names else "Nothing is playing."
        elif act == "lock": r = sh("loginctl", "lock-session")
        elif act in ("wifi_on", "wifi_off"): r = sh("nmcli", "radio", "wifi", act[5:])
        elif act in ("bluetooth_on", "bluetooth_off"): r = sh("bluetoothctl", "power", act[10:])
        elif act in ("airplay_on", "airplay_off"): r = sh("systemctl", "--user", "start" if act.endswith("on") else "stop", "tessera-airplay")
        elif act in ("glow", "background"): r = sh("tessera-" + act, str(v))
        elif act == "backup":
            if not (desk.CONF / "backup.json").exists(): outside("tessera-backup"); return "Choose a drive for your backups first. I opened Backup for you."
            outside("tessera-backup", "now"); return "Backing up now. I'll show a message when it's done."
        elif act == "screenshot": r = outside("spectacle", "-b", "-f")
        elif act == "show_desktop": desk.call("org.kde.KWin", "/KWin", "org.kde.KWin", "showDesktop", GLib.Variant("(b)", (True,))); return "Done."
        else: return "I don't know that setting."
        return "Done." if r.returncode == 0 else "That didn't work on this PC."
