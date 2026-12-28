"""Phone Drop: python3 tests/test_drop.py"""
import http.client, json, os, sys, tempfile, threading, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "overlay/usr/lib/tessera/link"))
import drop


class T(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name) / "in"; self.got, self.texts = [], []
        self.s = drop.Drop(self.d, self.got.append, self.texts.append, "127.0.0.1", 0); self.port = self.s.server.server_address[1]
    def tearDown(self): self.s.close(); self.t.cleanup()
    def ask(self, verb, path, body=None, key=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(verb, f"/{key or self.s.key}/{path}", body, {k.replace("_", "-"): v for k, v in h.items()}); r = c.getresponse(); out = r.status, r.read(), r.headers; c.close(); return out
    def send(self, name, body=b"x"): return self.ask("POST", "file", body, X_Drop="1", X_Name=name)[0]

    def test_swap(self):
        big = os.urandom(3_000_000)
        self.assertEqual(self.send("Holiday%20%C3%A9.jpg", big), 200); self.assertEqual((self.d / "Holiday é.jpg").read_bytes(), big)
        self.assertEqual(self.send("Holiday%20%C3%A9.jpg", b"2"), 200); self.assertEqual((self.d / "Holiday é (1).jpg").read_bytes(), b"2")
        self.assertEqual(self.ask("POST", "text", "hej ö".encode(), X_Drop="1")[0], 200); self.assertEqual(self.texts, ["hej ö"])
        p = Path(self.t.name) / "to phone.bin"; p.write_bytes(big); self.s.offer([p]); f = json.loads(self.ask("GET", "list")[1])["files"][0]
        s, b, h = self.ask("GET", "get/" + f["id"]); self.assertEqual((s, b), (200, big)); self.assertIn("attachment", h["Content-Disposition"])
        self.assertIn(b"Connected to", self.ask("GET", "")[1])

    def test_strangers(self):
        for k in ("wrong", "x" * 22, self.s.key[:-1]): self.assertEqual(self.ask("GET", "list", key=k)[0], 404)
        self.assertEqual(self.ask("POST", "file", b"x", X_Name="a")[0], 403)                 # sent by some other web page
        for p in ("get/../../etc/passwd", "get/%2e%2e/x", "get/", "etc/passwd", "../list"): self.assertEqual(self.ask("GET", p)[0], 404, p)
        self.assertEqual(self.ask("POST", "text", b"x" * 100_001, X_Drop="1")[0], 413); self.assertEqual(self.got, [])
        old = self.s.key; self.s.key = "new" * 8; self.assertEqual(self.ask("GET", "list", key=old)[0], 404)

    def test_names(self):
        for bad in ("../../.bashrc", "/etc/passwd", "..", "", ".hidden", "a/b\\c", "evil.desktop", "x.sh", "%2e%2e%2fup", "a%00b.txt", "n" * 900 + ".jpg", "photo%E2%80%AEgpj.sh"):
            self.assertEqual(self.send(bad), 200, bad)
        self.assertEqual({p.parent for p in self.got}, {self.d}); self.assertEqual(sorted(os.listdir(self.t.name)), ["in"])
        for p in self.d.iterdir():
            self.assertFalse(p.name.startswith(".")); self.assertNotIn(p.suffix, (".desktop", ".sh")); self.assertFalse(p.stat().st_mode & 0o111); self.assertLess(len(p.name), 150)

    def test_cut_off_and_full(self):
        import socket
        c = socket.create_connection(("127.0.0.1", self.port)); c.sendall(f"POST /{self.s.key}/file HTTP/1.1\r\nHost: x\r\nX-Drop: 1\r\nX-Name: half.bin\r\nContent-Length: 5000\r\n\r\nabc".encode()); c.close()
        import time; time.sleep(.6); self.assertEqual(list(self.d.iterdir()), [])
        self.assertEqual(self.ask("POST", "file", None, X_Drop="1", X_Name="huge", Content_Length=str(10**15))[0], 507)

    def test_many_at_once(self):
        r = []; ts = [threading.Thread(target=lambda i=i: r.append(self.send(f"f{i % 3}.txt", str(i).encode()))) for i in range(10)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(set(r), {200}); self.assertEqual(len(list(self.d.iterdir())), 10)


unittest.main()
