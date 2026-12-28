"""Tessera Backup: encrypted copies of the home folder on a drive of the person's choice, made with restic.

It only ever writes inside its own folder on that drive, and never formats or clears anything."""
import fcntl, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HOME = Path.home()
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "tessera"
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "tessera"
RUN = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "tessera-backup"
SETTINGS, KEY, LAST = CONF / "backup.json", CONF / "backup.key", STATE / "backup-last.json"
FOLDER = "Tessera Backup"
KEEP = ["--keep-hourly", "24", "--keep-daily", "14", "--keep-weekly", "8", "--keep-monthly", "12"]
# Things that can be downloaded or made again, and would only fill the drive.
SKIP = [".cache", ".local/share/Trash", ".local/share/tessera/models", ".local/share/containers", ".local/share/Steam/steamapps", ".local/share/baloo",
        ".local/share/flatpak", ".rustup", ".npm", ".mozilla/firefox/*/storage/default/*/cache", ".var/app/*/cache"]
SKIP_NAMES = ["node_modules", "__pycache__", ".venv", "*.part", "*.crdownload"]


class BackupError(Exception):
    """A problem worth showing as it is."""


def settings():
    try: return json.loads(SETTINGS.read_text())
    except (OSError, ValueError): return {}


def last():
    try: return json.loads(LAST.read_text())
    except (OSError, ValueError): return {}


def note(**k):
    STATE.mkdir(parents=True, exist_ok=True); t = LAST.with_suffix(".new"); t.write_text(json.dumps({**last(), **k})); t.replace(LAST)


def private(path, text):
    path.parent.mkdir(parents=True, exist_ok=True); t = path.with_suffix(".new"); t.unlink(missing_ok=True)
    fd = os.open(t, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as f: f.write(text)
    t.replace(path)


# --- drives
def drives(listing=None):
    """Drives a backup can go on: plugged in, writable kinds, and not the one this system lives on."""
    if listing is None:
        r = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,UUID,LABEL,FSTYPE,SIZE,MOUNTPOINTS,MODEL,TYPE,RO"], capture_output=True, text=True); listing = json.loads(r.stdout or "{}")
    out = []
    def points(d): return [m for m in (d.get("mountpoints") or []) if m] + [m for c in d.get("children", []) for m in points(c)]
    for disk in listing.get("blockdevices", []):
        if disk.get("ro") or any(m == "/" or m == "/cdrom" or m.startswith(("/boot", "/home")) or m == "[SWAP]" for m in points(disk)): continue
        for p in disk.get("children") or [disk]:
            if p.get("fstype") not in ("ext4", "btrfs", "xfs", "exfat", "ntfs", "vfat", "f2fs") or not p.get("uuid") or (p.get("size") or 0) < 4 * 10**9: continue
            if (p.get("label") or "").upper().startswith("TESSERA_"): continue       # the installer stick
            m = points(p)
            out.append({"uuid": p["uuid"], "path": p["path"], "name": p.get("label") or (disk.get("model") or "").strip() or "Drive", "size": p["size"], "at": m[0] if m else ""})
    return out


def reach(uuid):
    """Where the drive is mounted, mounting it if needed. None when it isn't plugged in."""
    d = next((d for d in drives() if d["uuid"] == uuid), None)
    if not d: return None
    if not d["at"]:
        r = subprocess.run(["udisksctl", "mount", "--no-user-interaction", "-b", d["path"]], capture_output=True, text=True, timeout=60)
        m = re.search(r" at (/.+?)\.?\s*$", r.stdout); d["at"] = m[1] if m else ""
    return Path(d["at"]) if d["at"] else None


# --- restic
def restic(repo, *args, key=None, **k):
    env = {**os.environ, "RESTIC_REPOSITORY": str(repo), "RESTIC_PASSWORD_FILE": str(key or KEY), "RESTIC_CACHE_DIR": str(HOME / ".cache/tessera-backup"), "RESTIC_PROGRESS_FPS": "2"}
    env.pop("RESTIC_PASSWORD", None)
    return subprocess.Popen(["restic", *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **k)


def ask(repo, *args, key=None, timeout=600):
    p = restic(repo, *args, key=key)
    try: out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired: p.kill(); p.communicate(); raise BackupError("The drive isn't answering. Unplug it, plug it back in and try again.")
    return p.returncode, out, err


def why(code, err):
    e = err.lower()
    if code == 12 or "wrong password" in e: return "That password doesn't match this backup."
    if code == 10: return "There is no Tessera backup on that drive."
    if "no space left" in e: return "The backup drive is full."
    if "input/output error" in e or "stale file" in e or "no such device" in e: return "The drive was disconnected, or it may be failing."
    if "read-only" in e: return "That drive can only be read, not written to. Windows fast startup can cause this."
    if "permission denied" in e: return "You don't have permission to write to that drive."
    return "The backup didn't finish: " + (err.strip().splitlines() or ["unknown problem"])[-1][:200]


def repo_on(mount, host=None): return mount / FOLDER / (host or settings().get("host") or os.uname().nodename)


def found(uuid):
    """Names of the PCs that already have a backup on this drive."""
    at = reach(uuid)
    try: return sorted(p.parent.name for p in (at / FOLDER).glob("*/config")) if at else []
    except OSError: return []


def set_up(uuid, password, host=None):
    """Chooses a drive. Uses the backup already on it when the password fits; never replaces one."""
    if len(password) < 8: raise BackupError("Use at least 8 characters.")
    if "\n" in password: raise BackupError("The password can't contain a line break.")
    at = reach(uuid)
    if not at: raise BackupError("That drive isn't plugged in.")
    host = host or os.uname().nodename
    if "/" in host or host in (".", ".."): raise BackupError("Unknown backup.")
    repo = repo_on(at, host); tmp = CONF / "backup.try"; private(tmp, password)
    try:
        if (repo / "config").exists():
            c, _, e = ask(repo, "cat", "config", key=tmp)
            if c: raise BackupError("This PC already has a backup on that drive, with a different password. Use that password." if c == 12 or "wrong password" in e.lower() else why(c, e))
        else:
            try: repo.mkdir(parents=True, exist_ok=True)
            except OSError as e: raise BackupError(why(1, str(e))) from e
            c, _, e = ask(repo, "init", key=tmp)
            if c: raise BackupError(why(c, e))
        tmp.replace(KEY)
    finally: tmp.unlink(missing_ok=True)
    private(SETTINGS, json.dumps({"uuid": uuid, "host": host, "name": next((d["name"] for d in drives() if d["uuid"] == uuid), "Drive"), "since": time.time()}))


def current_repo():
    s = settings()
    if not s or not KEY.exists(): raise BackupError("Backup isn't set up yet.")
    at = reach(s["uuid"])
    if not at: raise BackupError(f"Plug in {s['name']} first.")
    r = repo_on(at)
    if not (r / "config").exists(): raise BackupError("The backup is missing from that drive. Set it up again to start a new one.")
    return r


def inside(home, table=None):
    """Other drives and network folders attached somewhere inside the home folder. Copying those too could loop or fill the drive."""
    out = []
    for l in (table if table is not None else Path("/proc/self/mountinfo").read_text()).splitlines():
        at = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), l.split()[4])
        if at != str(home) and at.startswith(str(home).rstrip("/") + "/"): out.append(at)
    return out


def glob_safe(p): return re.sub(r"([\\*?\[])", r"\\\1", p)


def run(progress=lambda part: None, home=None):
    """One backup. Safe to interrupt at any moment: restic keeps every earlier copy whole."""
    RUN.mkdir(mode=0o700, exist_ok=True); lock = open(RUN / "lock", "w")
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: raise BackupError("A backup is already running.") from None
    home = Path(home or HOME)
    try:
        repo = current_repo(); ask(repo, "unlock")          # only clears locks left by a program that is gone
        cmd = ["backup", "--json", "--exclude-caches", "--tag", "tessera", "--host", os.uname().nodename]
        for s in SKIP: cmd += ["--exclude", str(home / s)]
        for s in SKIP_NAMES: cmd += ["--exclude", s]
        for m in inside(home): cmd += ["--exclude", glob_safe(m)]
        proof = f"{time.time()} {os.urandom(8).hex()}"; mark = home / ".config/tessera/backup.proof"; private(mark, proof)
        p = restic(repo, *cmd, ".", cwd=home); done = {}          # from inside, so a copy opens straight onto the files
        import threading
        errs = []; t = threading.Thread(target=lambda: errs.extend(p.stderr.readlines()), daemon=True); t.start()
        for line in p.stdout:
            try: m = json.loads(line)
            except ValueError: continue
            if m.get("message_type") == "status": progress(m.get("percent_done", 0))
            elif m.get("message_type") == "summary": done = m
        code = p.wait(); t.join(5); err = "".join(errs)
        # 3 means a copy was made but some files couldn't be read, such as one deleted while it ran.
        if code not in (0, 3) or not done: raise BackupError(why(code, err))
        # A copy only counts once something written a moment ago can be read back out of it.
        c, out, e = ask(repo, "dump", done.get("snapshot_id", "latest"), "/" + str(mark.relative_to(home)))
        if c or out != proof or not done.get("total_files_processed"): raise BackupError("The backup couldn't be read back, so it doesn't count. Try again, or use another drive.")
        missed = max(1, err.count('"message_type":"error"'))
        note(at=time.time(), ok=True, error="", missed=missed if code == 3 else 0, files=done.get("total_files_processed", 0), added=done.get("data_added_packed", done.get("data_added", 0)))
        old = last()
        ask(repo, "forget", "--tag", "tessera", "--group-by", "host", *KEEP)
        if time.time() - old.get("tidied", 0) > 7 * 86400:                      # weekly: free the space, and prove the copies can be read
            ask(repo, "prune", timeout=6 * 3600); c, _, e = ask(repo, "check", "--read-data-subset=5%", timeout=6 * 3600)
            if c: raise BackupError("A check found damage in the backup. The drive may be failing, so start a new backup on another one.")
            note(tidied=time.time())
        return last()
    except BackupError as e:
        note(ok=False, error=str(e), tried=time.time()); raise
    finally: lock.close()


def copies():
    c, out, e = ask(current_repo(), "snapshots", "--json", "--tag", "tessera")
    if c: raise BackupError(why(c, e))
    return [{"id": s["short_id"], "time": s["time"]} for s in reversed(json.loads(out or "[]"))]


def browse():
    """Shows every copy as ordinary read-only folders, named by date."""
    at = RUN / "copies"
    try: usable = os.path.ismount(at) and len(os.listdir(at / "snapshots")) > 0
    except OSError: usable = False
    if not usable:
        repo = current_repo(); close(); at.mkdir(parents=True, exist_ok=True, mode=0o700)          # a view left over from a crash is no use
        p = restic(repo, "mount", "--time-template", "2006-01-02 15.04", "--no-lock", str(at), start_new_session=True)
        for _ in range(100):
            if (at / "snapshots").is_dir(): break
            if p.poll() is not None: raise BackupError(why(p.returncode, p.stderr.read()))
            time.sleep(.2)
        else: p.terminate(); raise BackupError("The copies didn't open in time. Please try again.")
    return at / "snapshots"


def restore_all(progress=lambda part: None, snap="latest"):
    """Puts a whole copy in a new folder, so nothing you have now is overwritten."""
    if not re.fullmatch(r"latest|[0-9a-f]{8,64}", snap): raise BackupError("Unknown copy.")
    to = HOME / time.strftime("Restored %Y-%m-%d %H.%M.%S"); to.mkdir()
    p = restic(current_repo(), "restore", snap, "--tag", "tessera", "--target", str(to), "--json", "--verify")
    import threading
    errs = []; t = threading.Thread(target=lambda: errs.extend(p.stderr.readlines()), daemon=True); t.start()
    for line in p.stdout:
        try: m = json.loads(line)
        except ValueError: continue
        if m.get("message_type") == "status": progress(m.get("percent_done", 0))
    code = p.wait(); t.join(5)
    if code: raise BackupError(why(code, "".join(errs)))
    return to


def close():
    subprocess.run(["fusermount3", "-u", "-z", str(RUN / "copies")], capture_output=True)      # does nothing when it isn't open


def tell(title, text):
    subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.Notify",
                    "--", "Backup", "0", "tessera-backup", title, text, "[]", "{'desktop-entry': <'tessera-backup'>}", "15000"], capture_output=True)


def scheduled():
    """Runs every hour. Quiet when all is well; speaks up at most once a day when it isn't."""
    s = settings()
    if not s: return 0
    try: run(); return 0
    except BackupError as e:
        l = last(); good = l.get("at") or s["since"]; days = (time.time() - good) / 86400; away = str(e).startswith("Plug in")
        if (days > 7 if away else True) and time.time() - l.get("told", 0) > 86400:
            note(told=time.time()); tell("Your files aren't being backed up", f"Last backup: {int(days)} days ago. {e}" if away else str(e))
        return 0 if away else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a == ["scheduled"]: sys.exit(scheduled())
        if a == ["now"]:
            r = run(); print(f"Backed up {r['files']} files."); tell("Backup finished", f"{r['files']} files are safe."); sys.exit(0)
        if a == ["status"]:
            l = last(); print("Not set up yet." if not settings() else time.strftime("Last backup: %F %H:%M", time.localtime(l["at"])) if l.get("at") else "No backup yet."); sys.exit(0)
    except BackupError as e: print(e, file=sys.stderr); sys.exit(1)
    print("Usage: tessera-backup [now|status]", file=sys.stderr); sys.exit(2)
