"""Phone Drop: swap files and text with any phone through its browser, with no app.

It listens only while its window is open. The address holds a random key that is made fresh each time, and
only devices on the home network get an answer."""
import hmac, html, ipaddress, json, mimetypes, os, re, secrets, shutil, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

PORT = 35010
SPARE = 2 * 1024**3                 # always leave this much disk free
MAX_TEXT = 100_000


def my_address():
    """This PC's address on the home network. Nothing is sent: it only asks which way out would be used."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try: s.connect(("192.0.2.1", 9)); a = s.getsockname()[0]
        except OSError: return None
    return a if ipaddress.ip_address(a).is_private and not a.startswith("127.") else None


def safe_name(raw):
    """A plain file name: no folders, no hidden files, nothing a file manager would run by itself."""
    n = re.sub(r"[\x00-\x1f\x7f/\\:*?\"<>|\u202a-\u202e\u2066-\u2069]", "_", unquote(raw or "")).strip(" .")
    stem, dot, ext = n.rpartition(".")
    n = (stem[:120] + dot + ext[:12]) if dot and stem else n[:120]
    if n.lower().endswith((".desktop", ".appimage", ".sh", ".run", ".directory")): n += ".txt"
    return n or "file"


def fresh_path(folder, name):
    """Opens a new file, never an existing one."""
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem: stem, ext, dot = name, "", ""
    for i in range(10000):
        p = folder / (name if not i else f"{stem} ({i}){dot}{ext}")
        try: return p, os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        except FileExistsError: continue
    raise OSError("Too many files with this name")


PAGE = (Path(__file__).parent / "drop.html").read_text()


class Drop:
    def __init__(self, folder, on_file=lambda p: None, on_text=lambda t: None, host="0.0.0.0", port=PORT):
        self.folder, self.on_file, self.on_text = Path(folder), on_file, on_text
        self.key, self.files, self.text, self.seen = secrets.token_urlsafe(16), {}, "", time.monotonic()
        self.slots = threading.BoundedSemaphore(12)
        drop = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version, server_version, sys_version, timeout = "HTTP/1.1", "Tessera", "", 60
            def log_message(self, *a): pass
            def do_GET(self): drop.answer(self, "GET")
            def do_POST(self): drop.answer(self, "POST")

        class Server(ThreadingHTTPServer):
            daemon_threads, allow_reuse_address = True, True
            def verify_request(self, req, who):
                try: a = ipaddress.ip_address(who[0]); return a.is_private or a.is_loopback or a.is_link_local
                except ValueError: return False
            def handle_error(self, *a): pass
        self.server = Server((host, port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, address): return f"http://{address}:{self.server.server_address[1]}/{self.key}/"
    def close(self): self.key = secrets.token_urlsafe(16); self.server.shutdown(); self.server.server_close()

    def offer(self, paths):
        """Files the person picked for the phone. Nothing else on the PC can be asked for."""
        for p in map(Path, paths):
            if p.is_file(): self.files[secrets.token_urlsafe(9)] = p

    # --- requests
    @staticmethod
    def reply(h, code, body=b"", kind="text/plain; charset=utf-8", **more):
        h.send_response(code); h.send_header("Content-Type", kind); h.send_header("Content-Length", str(len(body)))
        for k, v in {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'", **more}.items(): h.send_header(k, v)
        if code >= 400: h.send_header("Connection", "close"); h.close_connection = True
        h.end_headers(); h.wfile.write(body)

    def answer(self, h, verb):
        key, _, rest = h.path.split("?")[0].lstrip("/").partition("/")
        if not hmac.compare_digest(key.encode(), self.key.encode()):
            time.sleep(.3); return self.reply(h, 404, b"Scan the code on the PC again.")
        if not self.slots.acquire(blocking=False): return self.reply(h, 503, b"Busy. Try again in a moment.")
        self.seen = time.monotonic()
        try:
            if verb == "GET" and rest == "": return self.reply(h, 200, PAGE.replace("@PC@", html.escape(socket.gethostname())).encode(), "text/html; charset=utf-8")
            if verb == "GET" and rest == "list":
                return self.reply(h, 200, json.dumps({"text": self.text, "files": [{"id": i, "name": p.name, "size": p.stat().st_size} for i, p in list(self.files.items()) if p.is_file()]}).encode(), "application/json")
            if verb == "GET" and rest.startswith("get/"): return self.give(h, self.files.get(rest[4:]))
            if verb == "POST" and h.headers.get("X-Drop") != "1": return self.reply(h, 403)       # other web pages can't send this
            if verb == "POST" and rest == "text": return self.take_text(h)
            if verb == "POST" and rest == "file": return self.take_file(h)
            self.reply(h, 404)
        except (OSError, ValueError): h.close_connection = True
        finally: self.slots.release(); self.seen = time.monotonic()

    def give(self, h, p):
        if not p or not p.is_file(): return self.reply(h, 404, b"That file isn't offered any more.")
        with open(p, "rb") as f:
            size = os.fstat(f.fileno()).st_size
            h.send_response(200); h.send_header("Content-Type", mimetypes.guess_type(p.name)[0] or "application/octet-stream"); h.send_header("Content-Length", str(size))
            h.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(p.name)}"); h.send_header("X-Content-Type-Options", "nosniff"); h.send_header("Cache-Control", "no-store"); h.end_headers()
            shutil.copyfileobj(f, h.wfile, 1 << 18)

    def length(self, h):
        n = h.headers.get("Content-Length", ""); return int(n) if n.isdigit() else -1

    def take_text(self, h):
        n = self.length(h)
        if not 0 < n <= MAX_TEXT: return self.reply(h, 413, b"That text is too long.")
        self.on_text(h.rfile.read(n).decode(errors="replace")); self.reply(h, 200, b"ok")

    def take_file(self, h):
        n = self.length(h); self.folder.mkdir(parents=True, exist_ok=True)
        if n < 0: return self.reply(h, 411)
        if n > shutil.disk_usage(self.folder).free - SPARE: return self.reply(h, 507, b"There isn't enough space on the PC.")
        part, fd = fresh_path(self.folder, "." + secrets.token_hex(6) + ".part"); left = n
        try:
            with os.fdopen(fd, "wb") as f:
                while left:
                    b = h.rfile.read(min(1 << 18, left))
                    if not b: raise OSError("The phone stopped sending")
                    f.write(b); left -= len(b); self.seen = time.monotonic()
            done, fd = fresh_path(self.folder, safe_name(h.headers.get("X-Name"))); os.close(fd); part.replace(done)
        finally: part.unlink(missing_ok=True)
        self.on_file(done); self.reply(h, 200, b"ok")
