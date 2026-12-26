#!/usr/bin/env python3
"""Drive a test VM.
  vm.py start NAME [--iso F] [--disk F] [--bios] [--insecure] [--mem 5G]
  vm.py shot NAME out.png | key NAME ctrl-alt-f2 ... | type NAME "text" | click NAME x y (0-1 fractions)
  vm.py serial NAME "cmd" [timeout] | stop NAME
"""
import json, os, re, shutil, socket, subprocess, sys, time
D = "/var/tmp/tessera-vm"

def qmp(n, *cmds):
    s = socket.socket(socket.AF_UNIX); s.connect(f"{D}/{n}/qmp"); f = s.makefile("rw")
    f.readline(); out = []
    for c, a in [("qmp_capabilities", None), *cmds]:
        f.write(json.dumps({"execute": c, **({"arguments": a} if a else {})}) + "\n"); f.flush()
        while True:
            r = json.loads(f.readline())
            if "return" in r or "error" in r: break
        if "error" in r: raise SystemExit(r["error"])
        out.append(r["return"])
    return out

def key(n, combo):
    qmp(n, ("send-key", {"keys": [{"type": "qcode", "data": k} for k in combo.split("-")], "hold-time": 12})); time.sleep(.3)

NAMES = {" ": "spc", "\n": "ret", "-": "minus", "=": "equal", ".": "dot", ",": "comma", "/": "slash", ";": "semicolon", "'": "apostrophe", "\\": "backslash", "`": "grave_accent", "[": "bracket_left", "]": "bracket_right"}
SHIFT = dict(zip('!@#$%^&*()_+{}|:"<>?~', "1 2 3 4 5 6 7 8 9 0 minus equal bracket_left bracket_right backslash semicolon apostrophe comma dot slash grave_accent".split()))

def start(n, a):
    d = f"{D}/{n}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    opt = lambda k, v=None: a[a.index(k) + 1] if k in a else v
    c = ["qemu-system-x86_64", "-machine", "q35,smm=on", "-cpu", opt("--cpu", "max,-avx,-avx2,-f16c,-fma"), "-accel", "tcg,thread=multi,tb-size=1024", "-smp", "4", "-m", opt("--mem", "5G"),
         "-device", "virtio-vga,xres=1440,yres=900", "-display", "none", "-device", "virtio-tablet", "-device", "virtio-keyboard",
         "-nic", "user,model=virtio-net-pci", "-qmp", f"unix:{d}/qmp,server,nowait",
         "-chardev", f"socket,id=s0,path={d}/serial,server=on,wait=off,logfile={d}/serial.log", "-serial", "chardev:s0", "-daemonize", "-pidfile", f"{d}/pid"]
    if "--bios" not in a:
        ms = "" if "--insecure" in a else ".ms"; v = f"{opt('--disk', d + '/x')}.vars"
        if "--iso" in a or not os.path.exists(v): shutil.copy(f"/usr/share/OVMF/OVMF_VARS_4M{ms}.fd", v)
        c += ["-global", "driver=cfi.pflash01,property=secure,value=on", "-drive", f"if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M{'.secboot' if ms else ''}.fd", "-drive", f"if=pflash,format=raw,file={v}"]
    if "--iso" in a: c += ["-drive", f"if=none,id=usb,format=raw,readonly=on,file={opt('--iso')}", "-device", "qemu-xhci", "-device", "usb-storage,drive=usb,bootindex=1"]
    if "--disk" in a: c += ["-drive", f"if=none,id=hd,format=qcow2,cache=unsafe,file={opt('--disk')}", "-device", "nvme,drive=hd,serial=t1,bootindex=2"]
    subprocess.run(c, check=True)

def serial(n, cmd, t=60):
    s = socket.socket(socket.AF_UNIX); s.connect(f"{D}/{n}/serial"); s.settimeout(1); mark = f"E{time.time_ns()}"
    s.sendall(f"{cmd}; echo {mark[:3]}''{mark[3:]}:$?\n".encode()); buf = ""; end = time.time() + t
    while time.time() < end and not re.search(mark + r":\d+", buf):
        try: buf += s.recv(65536).decode(errors="replace")
        except TimeoutError: pass
    return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)", "", buf)

if __name__ == "__main__":
    v, n, *a = sys.argv[1:]
    if v == "start": start(n, a)
    elif v == "shot":
        p = f"{D}/{n}/s.ppm"; qmp(n, ("screendump", {"filename": p})); time.sleep(.3); subprocess.run(["convert", p, a[0]], check=True)
    elif v == "key": [key(n, k) for k in a]
    elif v == "type":
        for ch in a[0]:
            key(n, "shift-" + SHIFT[ch] if ch in SHIFT else "shift-" + ch.lower() if ch.isupper() else NAMES.get(ch, ch))
    elif v == "click":
        x, y = (int(float(f) * 32767) for f in a[:2]); b = lambda d: {"type": "btn", "data": {"button": "left", "down": d}}
        qmp(n, ("input-send-event", {"events": [{"type": "abs", "data": {"axis": "x", "value": x}}, {"type": "abs", "data": {"axis": "y", "value": y}}]}))
        time.sleep(.4); qmp(n, ("input-send-event", {"events": [b(True)]})); time.sleep(.12); qmp(n, ("input-send-event", {"events": [b(False)]}))
    elif v == "serial": print(serial(n, a[0], int(a[1]) if len(a) > 1 else 60))
    elif v == "stop": os.kill(int(open(f"{D}/{n}/pid").read()), 15)
