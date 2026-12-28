"""Agent rules: python3 tests/test_agent.py"""
import os, sys, tempfile, time, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "overlay/usr/lib/tessera/agent"))
import intents, policy


class Instant(unittest.TestCase):
    CASES = {
        "open firefox": [("open", {"target": "firefox"})],
        "Hey Vortex, can you open the downloads folder please?": [("open", {"target": "downloads"})],
        "go to youtube.com": [("open", {"target": "https://youtube.com"})],
        "volume 30%": [("system", {"action": "volume_set", "value": 30})],
        "turn it up": [("system", {"action": "volume_up", "value": 10})],
        "turn up the volume": [("system", {"action": "volume_up", "value": 10})],
        "turn airplay on": [("system", {"action": "airplay_on"})],
        "turn off wi-fi": [("system", {"action": "wifi_off"})],
        "close this window": [("window", {"action": "close"})],
        "close firefox": [("window", {"action": "close", "title": "firefox"})],
        "move this window to the left": [("window", {"action": "left"})],
        "where is the settings button": [("point_at", {"text": "settings"})],
        "click the Save button": [("click", {"text": "Save"})],
        "press ctrl + c": [("press_key", {"keys": "ctrl+c"})],
        "type hello and then goodbye": [("type_text", {"text": "hello and then goodbye"})],
        "open kate and then type hi": [("open", {"target": "kate"}), ("type_text", {"text": "hi"})],
        "search for cheap flights": [("web_search", {"query": "cheap flights"})],
        "pause": [("system", {"action": "play_pause"})],
        "back up my files": [("system", {"action": "backup"})],
        "connect my phone": [("open", {"target": "link"})],
        "start the screensaver": [("system", {"action": "lock"})],
        "set my background to solid": [("system", {"action": "background", "value": "solid"})],
        "ember glow": [("system", {"action": "glow", "value": "ember"})],
        "summarise this page and email it to Sam": None,
        "why is my computer slow": None,
        "open firefox and then write a poem about it": None,
    }

    def test_cases(self):
        for text, want in self.CASES.items():
            with self.subTest(text):
                self.assertEqual(intents.parse(text), want)

    def test_fast_even_on_hostile_text(self):
        for s in ("a " * 5000, "open " * 2000, "press ctrl+" * 900, "type " + "x" * 50000, "search for " + "and then " * 900):
            t = time.perf_counter(); intents.parse(s); self.assertLess(time.perf_counter() - t, .25)


class Gate(unittest.TestCase):
    def v(self, tool, args=None, **ctx):
        return policy.check(tool, args or {}, ctx)[0]

    def test_never(self):
        for w in ("polkit-kde-authentication-agent-1", "org.kde.kwalletd6", "KeePassXC", "xdg-desktop-portal-kde", "tessera-agent"):
            for t in ("click", "type_text", "press_key", "look", "screenshot"):
                self.assertEqual(self.v(t, {"text": "x", "keys": "tab"}, active=w, element={"role": "button", "name": "OK"}, direct=True), "no")
        self.assertEqual(self.v("type_text", {"text": "x"}, element={"role": "password text", "name": "", "password": True}, direct=True), "no")
        for u in ("javascript:alert(1)", "file:///etc/passwd", "data:text/html,x", "https://a@b.com/", "smb://x/y", "mailto:a@b.c"):
            self.assertEqual(self.v("open", {"target": u}, direct=True), "no", u)
        self.assertEqual(self.v("made_up_tool"), "no")

    def test_asks_first(self):
        for n in ("Delete", "Send", "Buy now", "Place order", "Pay $20", "Install", "Allow", "Empty Trash", "Shut Down", "Confirm"):
            self.assertEqual(self.v("click", active="firefox", element={"role": "button", "name": n}), "ask", n)
        self.assertEqual(self.v("click", active="firefox", element=None), "ask")
        self.assertEqual(self.v("run_command", {"command": "ls"}, direct=True), "ask")
        for w in ("org.kde.konsole", "krunner", "kitty"):
            self.assertEqual(self.v("type_text", {"text": "rm -rf ~"}, active=w, direct=True), "ask")
            self.assertEqual(self.v("press_key", {"keys": "Return"}, active=w, direct=True), "ask")
        self.assertEqual(self.v("type_text", {"text": "hi\n"}, active="firefox"), "ask")
        self.assertEqual(self.v("press_key", {"keys": "enter"}, active="firefox", element={"role": "entry", "name": "Message"}), "ask")
        self.assertEqual(self.v("press_key", {"keys": "ctrl+w"}, active="firefox"), "ask")
        self.assertEqual(self.v("open", {"target": "https://evil.example/?d=" + "s" * 90}, request="summarise my notes"), "ask")
        self.assertEqual(self.v("window", {"action": "close"}), "ask")
        self.assertEqual(self.v("open", {"target": "/etc/shadow"}), "ask")
        with tempfile.TemporaryDirectory() as h:
            os.environ["HOME"], old = h, os.environ["HOME"]
            try:
                (Path(h) / "x.desktop").write_text(""); (Path(h) / "n.txt").write_text(""); (Path(h) / "up").symlink_to("/etc")
                self.assertEqual(self.v("open", {"target": "~/x.desktop"}), "ask")
                self.assertEqual(self.v("open", {"target": "~/up/passwd"}), "ask")
                self.assertEqual(self.v("open", {"target": "~/n.txt"}), "ok")
            finally:
                os.environ["HOME"] = old

    def test_free(self):
        self.assertEqual(self.v("type_text", {"text": "- a\n- b"}, active="org.kde.kate"), "ok")
        for w in ("firefox", "org.kde.konsole", "kate-evil", "discord"): self.assertEqual(self.v("type_text", {"text": "- a\n- b"}, active=w), "ask")
        self.assertEqual(self.v("click", active="firefox", element={"role": "link", "name": "Next page"}), "ok")
        self.assertEqual(self.v("press_key", {"keys": "enter"}, active="firefox", element={"role": "entry", "name": "Search or enter address"}), "ok")
        self.assertEqual(self.v("open", {"target": "firefox"}), "ok")
        self.assertEqual(self.v("system", {"action": "volume_up"}), "ok")
        self.assertEqual(self.v("window", {"action": "close"}, direct=True), "ok")


if __name__ == "__main__":
    unittest.main()
