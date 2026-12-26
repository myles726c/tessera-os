"""Shared logic for the Tessera AI app and the `ai` command.

Everything runs on this PC: llama-server listens on 127.0.0.1 only, and the
only network use is downloading a model the user picked.
"""
import fnmatch, hashlib, json, os, re, shutil, subprocess, time
import urllib.error, urllib.parse, urllib.request
from pathlib import Path

PORT = int(os.environ.get("TESSERA_AI_PORT", "11435"))
BASE = f"http://127.0.0.1:{PORT}"
HUB = os.environ.get("TESSERA_AI_HUB", "https://huggingface.co")
CATALOG = Path(os.environ.get("TESSERA_AI_CATALOG", "/usr/share/tessera/models.json"))
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "tessera"
MODELS = DATA / "models"
CURRENT = DATA / "current.gguf"
UNIT = "tessera-ai.service"

# Local traffic must never go to a configured web proxy.
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class AIError(Exception):
    """A problem worth showing to the user as-is."""


def catalog():
    return json.loads(CATALOG.read_text())


def ram_gb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemTotal:"):
            return int(line.split()[1]) / 1024 / 1024
    return 0


def recommended():
    """Largest catalog model that fits; reported RAM is a little under the label."""
    have = ram_gb() * 1.1
    fits = [m for m in catalog() if m["ram_gb"] <= have]
    return max(fits, key=lambda m: m["ram_gb"]) if fits else catalog()[0]


def model_path(mid):
    return MODELS / f"{mid}.gguf"


def installed():
    """Catalog ids and any extra .gguf files the user dropped in the folder."""
    return sorted(p.stem for p in MODELS.glob("*.gguf")) if MODELS.is_dir() else []


def current():
    return Path(os.readlink(CURRENT)).stem if CURRENT.is_symlink() and CURRENT.exists() else None


def use(mid):
    p = model_path(mid)
    if mid not in installed():
        raise AIError(f"Model '{mid}' is not on this PC. Get it with: ai pull {mid}")
    tmp = CURRENT.with_suffix(".new")
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(p)
    tmp.replace(CURRENT)
    if running():
        _systemctl("restart")


def remove(mid):
    if mid not in installed():
        raise AIError(f"Model '{mid}' is not on this PC.")
    if current() == mid:
        _systemctl("stop", check=False)
        CURRENT.unlink()
    model_path(mid).unlink()


def _hub(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "tessera-os", **(headers or {})})
    try:
        return urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        raise AIError(f"The model site answered with error {e.code}.") from e
    except (urllib.error.URLError, OSError) as e:
        raise AIError("Could not reach the model site. Check your internet connection.") from e


def pull(mid, progress=lambda done, total: None, cancelled=lambda: False):
    """Download a catalog model. Resumes, and checks the published SHA-256."""
    entry = next((m for m in catalog() if m["id"] == mid), None)
    if not entry:
        raise AIError(f"Unknown model '{mid}'. See: ai models")
    if mid in installed():
        return
    with _hub(f"{HUB}/api/models/{entry['repo']}/tree/main") as r:
        files = json.load(r)
    match = [f for f in files if fnmatch.fnmatch(f["path"], entry["pattern"]) and f.get("lfs")]
    if not match:
        raise AIError("This model has moved and can't be downloaded right now.")
    f = match[0]
    total, want = f["lfs"]["size"], f["lfs"]["oid"].removeprefix("sha256:")
    MODELS.mkdir(parents=True, exist_ok=True)
    part = MODELS / f"{mid}.part"
    have = part.stat().st_size if part.exists() else 0
    if have > total:
        part.unlink(); have = 0
    if shutil.disk_usage(MODELS).free < total - have + 2 * 1024**3:
        raise AIError(f"Not enough free disk space. This model needs {total / 1e9:.1f} GB.")
    digest = hashlib.sha256()
    if have:
        with open(part, "rb") as old:
            while b := old.read(1 << 20):
                digest.update(b)
    if have < total:
        url = f"{HUB}/{entry['repo']}/resolve/main/{urllib.parse.quote(f['path'])}"
        with _hub(url, {"Range": f"bytes={have}-"} if have else {}) as r:
            if have and r.status != 206:      # server ignored the resume request
                have, digest = 0, hashlib.sha256()
            with open(part, "ab" if have else "wb") as out:
                while True:
                    if cancelled():
                        raise AIError("Download paused. Start it again to continue.")
                    try:
                        b = r.read(1 << 20)
                    except OSError as e:
                        raise AIError("The connection dropped. Start again to continue.") from e
                    if not b:
                        break
                    out.write(b); digest.update(b); have += len(b)
                    progress(have, total)
    if have < total:
        raise AIError("The connection dropped. Start again to continue.")
    if digest.hexdigest() != want:
        part.unlink()
        raise AIError("The download was damaged, so it was deleted. Please try again.")
    part.replace(model_path(mid))
    if not current():
        use(mid)


def _systemctl(verb, check=True):
    r = subprocess.run(["systemctl", "--user", verb, UNIT], capture_output=True, text=True)
    if check and r.returncode:
        raise AIError("The AI engine could not start. Details: journalctl --user -u tessera-ai")


def running():
    try:
        with _local.open(f"{BASE}/health", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def ensure_running(timeout=180):
    if not current():
        raise AIError("No AI model yet. Open Tessera AI to pick one, or run: ai pull "
                      + recommended()["id"])
    if running():
        return
    _systemctl("start")
    end = time.time() + timeout
    while time.time() < end:
        if running():
            return
        s = subprocess.run(["systemctl", "--user", "is-failed", UNIT], capture_output=True, text=True)
        if s.stdout.strip() == "failed":
            break
        time.sleep(0.5)
    raise AIError("The AI engine did not start. Details: journalctl --user -u tessera-ai")


def chat(messages, cancelled=lambda: False, **opts):
    """Yield text pieces of the reply."""
    ensure_running()
    body = {"messages": messages, "stream": True,
            "chat_template_kwargs": {"enable_thinking": False}, **opts}
    req = urllib.request.Request(f"{BASE}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with _local.open(req, timeout=600) as r:
            for raw in r:
                if cancelled():
                    return
                line = raw.decode().strip()
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                msg = json.loads(line[6:])
                if "error" in msg:
                    raise AIError(msg["error"].get("message", "The AI engine reported a problem."))
                for c in msg.get("choices", []):
                    if t := c.get("delta", {}).get("content"):
                        yield t
    except urllib.error.HTTPError as e:
        try:
            why = json.load(e)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            why = f"error {e.code}"
        raise AIError(f"The AI engine reported a problem: {why}") from e
    except (urllib.error.URLError, OSError) as e:
        raise AIError("Lost contact with the AI engine. Please try again.") from e


def first_command(text):
    """Pull one shell command out of a model reply."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"```(?:\w+)?\n(.*?)```", text, re.S)
    text = (m.group(1) if m else text).strip().strip("`").strip()
    return re.sub(r"^\$ ", "", text)
