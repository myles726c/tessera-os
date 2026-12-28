"""Backup: python3 tests/test_backup.py   (the second half needs restic)"""
import json, os, shutil, sys, tempfile, time, unittest
from pathlib import Path
sys.dont_write_bytecode = True
T = tempfile.mkdtemp(); H = Path(T) / "home"; H.mkdir()
os.environ.update(HOME=str(H), XDG_RUNTIME_DIR=T + "/run"); os.mkdir(T + "/run")
for k in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"): os.environ.pop(k, None)
sys.path.insert(0, str(Path(__file__).parent.parent / "overlay/usr/lib/tessera/backup"))
import core


real_drives = core.drives


class Drives(unittest.TestCase):
    def test_other_drives_inside_home(self):
        t = "1 0 8:1 / / rw - ext4 a rw\n2 1 0:5 / /home/sam/My\\040Cloud rw - fuse.x x rw\n3 1 0:6 / /home/samuel/x rw - y y rw\n4 1 0:7 / /home/sam rw - ext4 b rw"
        self.assertEqual(core.inside(Path("/home/sam"), t), ["/home/sam/My Cloud"]); self.assertEqual(core.glob_safe("/a/b[1]*"), "/a/b\\[1]\\*")

    def test_never_offers_the_system(self):
        P = lambda **k: {"ro": False, "label": None, "mountpoints": [None], "model": None, **k}
        l = {"blockdevices": [
            P(name="nvme0n1", path="/dev/nvme0n1", uuid=None, fstype=None, size=256e9, children=[P(name="a", path="/dev/a", uuid="1", fstype="vfat", size=1e9, mountpoints=["/boot/efi"]), P(name="b", path="/dev/b", uuid="2", fstype="ext4", size=255e9, mountpoints=["/"])]),
            P(name="nvme1n1", path="/dev/n", uuid=None, fstype=None, size=9e11, children=[P(name="l", path="/dev/l", uuid="9", fstype="crypto_LUKS", size=9e11, children=[P(name="r", path="/dev/mapper/r", uuid="8", fstype="ext4", size=9e11, mountpoints=["/home"])])]),
            P(name="sda", path="/dev/sda", uuid=None, fstype=None, size=1e12, model="Seagate ", children=[P(name="s1", path="/dev/sda1", uuid="3", fstype="ntfs", size=1e12), P(name="s2", path="/dev/sda2", uuid="4", fstype="vfat", size=2e8)]),
            P(name="sdb", path="/dev/sdb", uuid="5", fstype="exfat", size=64e9, label="PHOTOS", mountpoints=["/media/x/PHOTOS"]),
            P(name="sdc", path="/dev/sdc", uuid="6", fstype="iso9660", size=31e9), P(name="sr0", path="/dev/sr0", uuid="7", fstype="udf", size=9e9, ro=True)]}
        self.assertEqual([(d["uuid"], d["name"], d["at"]) for d in real_drives(l)], [("3", "Seagate", ""), ("5", "PHOTOS", "/media/x/PHOTOS")])


@unittest.skipUnless(shutil.which("restic"), "needs restic")
class Copies(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=T)); (self.d / "mine.txt").write_text("already here"); self.there = True
        core.reach = lambda u: self.d if self.there else None; core.drives = lambda l=None: [{"uuid": "u", "name": "Seagate", "path": "/dev/x", "size": 1, "at": str(self.d)}]
        for f in (core.SETTINGS, core.KEY, core.LAST): f.unlink(missing_ok=True)
        for p in H.iterdir(): p.name != ".config" and (shutil.rmtree(p) if p.is_dir() else p.unlink())
        (H / "Documents").mkdir(); (H / "Documents/plan é.txt").write_text("v1"); (H / "big.bin").write_bytes(os.urandom(3_000_000))
        (H / ".cache").mkdir(); (H / ".cache/junk").write_text("junk"); (H / "app/node_modules").mkdir(parents=True); (H / "app/node_modules/x").write_text("x")

    def test_there_and_back(self):
        core.set_up("u", "correct horse"); self.assertEqual(core.KEY.stat().st_mode & 0o777, 0o600)
        seen = []; r = core.run(seen.append); self.assertTrue(r["ok"]); self.assertEqual(r["missed"], 0)
        big = (H / "big.bin").read_bytes(); (H / "Documents/plan é.txt").write_text("v2 broken"); (H / "big.bin").unlink(); time.sleep(1.1); core.run()
        c = core.copies(); self.assertEqual(len(c), 2)
        to = core.restore_all(snap=c[1]["id"]); got = to
        self.assertEqual((got / "big.bin").read_bytes(), big); self.assertEqual((got / "Documents/plan é.txt").read_text(), "v1")
        self.assertFalse((got / ".cache").exists()); self.assertFalse((got / "app/node_modules").exists())
        if os.access("/dev/fuse", os.W_OK):
            at = core.browse(); days = sorted(p.name for p in at.iterdir()); self.assertRegex(days[0], r"^20\d\d-\d\d-\d\d \d\d\.\d\d"); self.assertEqual((at / "latest/Documents/plan é.txt").read_text(), "v2 broken")
            self.assertRaises(OSError, (at / "latest/new").write_text, "x"); core.close(); self.assertFalse((at / "latest").exists())
        self.assertEqual((H / "Documents/plan é.txt").read_text(), "v2 broken")                       # what you have now is left alone
        self.assertEqual((self.d / "mine.txt").read_text(), "already here"); self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["Tessera Backup", "mine.txt"])
        for f in (self.d / "Tessera Backup").rglob("*"): self.assertFalse(f.is_file() and b"v2 broken" in f.read_bytes())

    def test_passwords_and_drives(self):
        for bad in ("short", "has\nbreak in it"): self.assertRaises(core.BackupError, core.set_up, "u", bad)
        core.set_up("u", "correct horse"); core.run()
        with self.assertRaisesRegex(core.BackupError, "different password"): core.set_up("u", "wrong horse!")
        core.run(); core.SETTINGS.unlink(); core.KEY.unlink(); name = os.uname().nodename; self.assertEqual(core.found("u"), [name])
        core.set_up("u", "correct horse", name); self.assertEqual(len(core.copies()), 2)      # a new PC finds the old copies
        self.assertRaises(core.BackupError, core.set_up, "u", "correct horse", "../..")
        self.there = False
        with self.assertRaisesRegex(core.BackupError, "Plug in Seagate"): core.run()
        self.assertEqual(core.scheduled(), 0); self.assertFalse(core.last()["ok"])
        self.there = True; self.assertTrue(core.run()["ok"]); self.assertRaises(core.BackupError, core.restore_all, snap="latest; rm -rf ~")

    def test_damage_is_noticed(self):
        core.set_up("u", "correct horse"); core.run(); core.note(tidied=0)
        packs = sorted((self.d / "Tessera Backup").rglob("data/*/*"), key=lambda p: p.stat().st_size); p = packs[-1]; os.chmod(p, 0o600); b = bytearray(p.read_bytes()); b[len(b) // 2] ^= 255; p.write_bytes(b)
        real = core.ask; core.ask = lambda r, *a, **k: real(r, *[x.replace("5%", "100%") for x in a], **k)
        try:
            with self.assertRaisesRegex(core.BackupError, "damage"): core.run()
        finally: core.ask = real

    def test_empty_copy_is_a_failure(self):
        core.set_up("u", "correct horse"); real = core.restic
        core.restic = lambda r, *a, **k: real(r, *(["backup", "--exclude", "*.*"] + list(a[1:]) if a[0] == "backup" else a), **k)
        try:
            with self.assertRaisesRegex(core.BackupError, "read back"): core.run()
        finally: core.restic = real
        self.assertFalse(core.last()["ok"]); self.assertNotIn("at", core.last())

    def test_two_at_once(self):
        import fcntl
        core.set_up("u", "correct horse"); core.RUN.mkdir(exist_ok=True); l = open(core.RUN / "lock", "w"); fcntl.flock(l, fcntl.LOCK_EX)
        with self.assertRaisesRegex(core.BackupError, "already"): core.run()
        l.close()


try: unittest.main()
finally: shutil.rmtree(T, ignore_errors=True)
