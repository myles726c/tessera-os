#!/usr/bin/env python3
"""AI engine tests against a fake model site. Set TINY_MODEL and LLAMA_ROOT to also run the real engine."""
import hashlib, http.server, json, os, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
BLOB = os.urandom(5 << 20); STATE = {"corrupt": False, "drop": 0, "ranges": []}

class Hub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if "/tree/" in self.path:
            b = json.dumps([{"path": "README.md"}, {"path": "Test-Q4_K_M.gguf", "lfs": {"oid": hashlib.sha256(BLOB).hexdigest(), "size": len(BLOB)}}]).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        rng = self.headers.get("Range"); STATE["ranges"].append(rng); s = int(rng[6:-1]) if rng else 0
        b = BLOB[s:]
        if STATE["corrupt"]: b = b"x" + b[1:]
        self.send_response(206 if rng else 200); self.send_header("Content-Length", str(len(b))); self.end_headers()
        self.wfile.write(b[:STATE["drop"]] if STATE["drop"] else b)

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hub); threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp()); cat = tmp / "models.json"
cat.write_text(json.dumps([dict(id="t", name="T", note="", repo="a/b", pattern="*Q4_K_M.gguf", size_gb=.1, ram_gb=1)]))
os.environ.update(XDG_DATA_HOME=str(tmp), TESSERA_AI_HUB=f"http://127.0.0.1:{srv.server_port}", TESSERA_AI_CATALOG=str(cat), TESSERA_AI_PORT="18435", no_proxy="127.0.0.1", NO_PROXY="127.0.0.1")
sys.path.insert(0, str(HERE / "overlay/usr/lib/tessera"))
from tessera_ai import core

class T(unittest.TestCase):
    def setUp(self):
        STATE.update(corrupt=False, drop=0, ranges=[])
        core.CURRENT.unlink(missing_ok=True)
        for p in core.MODELS.glob("*"): p.unlink()
    def test_download_selects_model(self):
        core.pull("t"); self.assertEqual(core.model_path("t").read_bytes(), BLOB); self.assertEqual(core.current(), "t")
    def test_dropped_download_resumes(self):
        STATE["drop"] = 2 << 20
        with self.assertRaises(core.AIError): core.pull("t")
        STATE["drop"] = 0; core.pull("t")
        self.assertRegex(STATE["ranges"][-1], r"bytes=[1-9]\d*-"); self.assertEqual(core.model_path("t").read_bytes(), BLOB)
    def test_damaged_download_is_rejected(self):
        STATE["corrupt"] = True
        with self.assertRaisesRegex(core.AIError, "damaged"): core.pull("t")
        self.assertEqual(core.installed(), []); self.assertIsNone(core.current())
    def test_no_model_message(self):
        with self.assertRaisesRegex(core.AIError, "ai pull t"): list(core.chat([]))
    def test_command_parsing(self):
        for t in ("```bash\nls -la\n```", "`ls -la`", "$ ls -la", "<think>hm</think>\n```\nls -la\n```"): self.assertEqual(core.first_command(t), "ls -la")
    @unittest.skipUnless(os.environ.get("TINY_MODEL"), "no engine")
    def test_real_engine_and_cli(self):
        core.MODELS.mkdir(parents=True, exist_ok=True); core.model_path("tiny").write_bytes(Path(os.environ["TINY_MODEL"]).read_bytes()); core.use("tiny")
        unit = (HERE / "overlay/usr/lib/systemd/user/tessera-ai.service").read_text()
        args = next(l for l in unit.splitlines() if l.startswith("ExecStart="))[10:].replace("11435", "18435").replace("%h/.local/share/tessera/current.gguf", "/tmp/m.gguf").split()
        root = os.environ["LLAMA_ROOT"]; Path(root, "tmp/m.gguf").write_bytes(core.CURRENT.read_bytes())
        p = subprocess.Popen(["chroot", root, *args], stdout=open(tmp / "log", "w"), stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                if core.running(): break
                self.assertIsNone(p.poll(), (tmp / "log").read_text()[-1500:]); time.sleep(.2)
            self.assertGreater(len("".join(core.chat([{"role": "user", "content": "hi"}], max_tokens=12))), 0)
            code = (HERE / "overlay/usr/bin/ai").read_text().replace("/usr/lib/tessera", str(HERE / "overlay/usr/lib/tessera")).replace("def ask(messages, echo=True, **o):", "def ask(messages, echo=True, **o):\n    o['max_tokens'] = 12")
            r = subprocess.run([sys.executable, "-c", code, "what", "is", "this"], input="error: boom", text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(r.stdout.strip())
        finally: p.terminate(); p.wait(); Path(root, "tmp/m.gguf").unlink()
unittest.main(verbosity=2)
