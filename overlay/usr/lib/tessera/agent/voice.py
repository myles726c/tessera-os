"""Hold to talk. The microphone is open only while the key or the vortex is held, and speech becomes text on this PC.
The sound itself is kept in memory-backed storage for the second it takes to read it, then deleted."""
import array, hashlib, os, re, shutil, subprocess, sys, threading, time, wave
from pathlib import Path
sys.path.insert(0, "/usr/lib/tessera")
from tessera_ai import core
import desk

NAME, SIZE = "ggml-base.en.bin", 147964211
SHA = "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002"
RATE, LONGEST = 16000, 30


def hint():
    """Words to expect, which makes names like Kate and Konsole come out right. The apps are the ones on this PC."""
    from gi.repository import Gio
    names = sorted({a.get_name() for a in Gio.AppInfo.get_all() if a.should_show() and len(a.get_name()) < 20}, key=lambda n: (n not in ("Firefox", "Kate", "Konsole", "Dolphin", "Discover", "Link", "Backup"), len(n)))[:32]
    return "Open " + ". Open ".join(names) + ". Close this window. Move this window to the left. Volume 30%. Click the save button."


def model(): return core.MODELS / NAME
def ready(): return model().exists() and shutil.which("whisper-cli") is not None


def download(progress=lambda part: None, stop=lambda: False):
    """Fetches the speech model once, and keeps it only if it is exactly the expected file."""
    core.MODELS.mkdir(parents=True, exist_ok=True); part = core.MODELS / (NAME + ".part"); h, n = hashlib.sha256(), 0
    if shutil.disk_usage(core.MODELS).free < 2 * 10**9: raise core.AIError("There isn't enough disk space for the voice download.")
    try:
        with core._hub(f"{core.HUB}/ggerganov/whisper.cpp/resolve/main/{NAME}") as r, open(part, "wb") as f:
            while b := r.read(1 << 20):
                if stop(): raise core.AIError("Download stopped.")
                f.write(b); h.update(b); n += len(b); progress(min(1.0, n / SIZE))
                if n > SIZE: break
        if h.hexdigest() != SHA: raise core.AIError("The voice download was damaged, so it was deleted. Please try again.")
        part.replace(model())
    except OSError as e: raise core.AIError("The connection dropped. Please try again.") from e
    finally: part.unlink(missing_ok=True)


def loudness(chunk):
    a = array.array("h", chunk[: len(chunk) // 2 * 2])
    return (sum(x * x for x in a[::4]) / max(1, len(a[::4]))) ** .5 / 32768


def tidy(text):
    """Drops the notes and stock phrases the model writes when it hears no words."""
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|♪[^♪]*♪?", " ", text); t = re.sub(r"\s+", " ", t).strip(" -\"")
    t = re.sub(r"^(Open|Close|Click)(?=[A-Z])", r"\1 ", t)
    return "" if re.fullmatch(r"(?:thank you|thanks for watching|bye|you|okay|\.|\s)*[.!]*", t, re.I) else t


class Ear:
    def __init__(self, level): self.level, self.p, self.data, self.loud, self.lock = level, None, bytearray(), 0.0, threading.Lock()

    def start(self):
        with self.lock:
            if self.p: return
            self.data, self.loud, self.began = bytearray(), 0.0, time.monotonic()
            self.p = subprocess.Popen(["pw-record", "--raw", "--rate", str(RATE), "--channels", "1", "--format", "s16", "--latency", "40ms", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self.t = threading.Thread(target=self._hear, args=(self.p,), daemon=True); self.t.start()

    def _hear(self, p):
        while b := p.stdout.read(1280):
            self.data += b; v = loudness(b); self.loud = max(self.loud, v); self.level(min(1.0, v * 9))
            if len(self.data) > LONGEST * RATE * 2: p.terminate(); break

    def stop(self):
        """Closes the microphone. Returns how long it was open."""
        with self.lock:
            if not self.p: return 0
            p, self.p = self.p, None; time.sleep(.12); p.terminate()         # a last moment, so the final word isn't cut
            try: p.wait(2)
            except subprocess.TimeoutExpired: p.kill()
            self.t.join(1); return time.monotonic() - self.began

    def text(self):
        if not self.data: raise desk.DeskError("I couldn't use the microphone. Check that one is connected.")
        if self.loud < .004: raise desk.DeskError("I didn't hear anything. Check that your microphone is on.")
        desk.RUN.mkdir(mode=0o700, exist_ok=True); f = desk.RUN / "heard.wav"
        try:
            with wave.open(str(f), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(bytes(self.data) + bytes(RATE))
            for more in ([], ["-ng"]):              # if the graphics card can't take it, the processor can
                r = subprocess.run(["whisper-cli", "-m", str(model()), "-f", str(f), "-nt", "-np", "-l", "en", "-t", str(min(8, os.cpu_count() or 4)), "--prompt", hint(), *more], capture_output=True, text=True, timeout=60)
                if r.returncode == 0: break
            else: raise desk.DeskError("I couldn't turn that into words. Please try again.")
        except subprocess.TimeoutExpired: raise desk.DeskError("That took too long to understand. Try something shorter.") from None
        finally: f.unlink(missing_ok=True); self.data = bytearray()
        t = tidy(r.stdout)
        if not t: raise desk.DeskError("I didn't catch any words. Try again a little closer to the microphone.")
        return t
