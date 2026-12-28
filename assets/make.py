#!/usr/bin/env python3
"""Draws the logo, icons, glass panel graphics and colour schemes.
usage: make.py ART_DIR ROOT   (ROOT is the tree the files go into)"""
import math, re, subprocess, sys
from pathlib import Path
out, root = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)

# Logo: three rhombic tiles that meet in a hexagon, lit from inside.
def logo(cols=("#e9fbff", "#28e1ff", "#7b4dff"), bg=None):
    c, r, g = 128, 104, 7
    p = [(c + r * math.sin(math.radians(60 * k)), c - r * math.cos(math.radians(60 * k))) for k in range(6)]
    s = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">'
    if bg:
        s += (f'<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg[0]}"/><stop offset="1" stop-color="{bg[1]}"/></linearGradient></defs>'
              f'<rect x="4" y="4" width="248" height="248" rx="58" fill="url(#b)" stroke="{bg[2]}" stroke-opacity=".7" stroke-width="5"/><g transform="translate(128 128) scale(.7) translate(-128 -128)">')
    for col, t in zip(cols, [(p[5], p[0], p[1]), (p[1], p[2], p[3]), (p[3], p[4], p[5])]):
        q = [(c, c), *t]; mx, my = sum(x for x, _ in q) / 4, sum(y for _, y in q) / 4; d = math.hypot(mx - c, my - c)
        pts = " ".join(f"{c + (x - c) * .9 + (mx - c) / d * g:.1f},{c + (y - c) * .9 + (my - c) / d * g:.1f}" for x, y in q)
        s += f'<polygon points="{pts}" fill="{col}" stroke="{col}" stroke-width="8" stroke-linejoin="round"/>'
    return s + ("</g>" if bg else "") + "</svg>"
(out / "tessera.svg").write_text(logo())
(out / "tessera-setup.svg").write_text(logo(bg=("#1a2547", "#080c1c", "#28e1ff")))
(out / "tessera-backup.svg").write_text(logo(("#ffffff", "#c9ffe9", "#3fd6a0"), ("#0c8a63", "#06302a", "#9ff0cf")))
(out / "tessera-link.svg").write_text(logo(("#ffffff", "#bff0ff", "#5aa9ff"), ("#1667c9", "#0a2350", "#9fd4ff")))
(out / "tessera-ai.svg").write_text(logo(("#ffffff", "#d5c8ff", "#a98bff"), ("#5b2bd9", "#1a0d4a", "#b79bff")))
for n in (256, 128, 64):
    subprocess.run(["rsvg-convert", "-w", str(n), out / "tessera.svg", "-o", out / f"logo-{n}.png"], check=True)

# Clear glass, cut in nine pieces the way Plasma expects: a light tint, a bright
# rim that catches the light at the top, and a hint of the accent at the bottom.
def frame(alpha, r=28, pad=6, bar=False):
    N, m, L = 120, 120 - 2 * r, "#ffffff"; b = "#0b1326"
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="160" height="700" viewBox="0 0 160 700"><defs>'
         '<style id="current-color-scheme" type="text/css">.ColorScheme-Highlight{color:#28e1ff}</style></defs>']
    accent = 'class="ColorScheme-Highlight" fill="currentColor"'
    fill = f'fill="{b}" fill-opacity="{alpha}"'; sheen = f'fill="{L}" fill-opacity=".075"'
    def rect(x, y, w, h, how): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" {how}/>'
    def piece(i, x, y, w, h, *lines): s.append(f'<g id="{i}">' + rect(x, y, w, h, fill) + rect(x, y, w, h, sheen) + "".join(rect(*l) for l in lines) + "</g>")
    lit = lambda a: f'fill="{L}" fill-opacity="{a}"'
    piece("top", r, 0, m, r, (r, 0, m, 1, lit(.62)), (r, 1, m, 1, lit(.20)), (r, 2, m, 2, lit(.06)))
    piece("bottom", r, N - r, m, r, (r, N - 1, m, 1, lit(.34)), (r, N - 2, m, 1, lit(.09)))
    piece("left", 0, r, r, m, (0, r, 1, m, lit(.44)), (1, r, 1, m, lit(.10))); piece("right", N - r, r, r, m, (N - 1, r, 1, m, lit(.26)))
    piece("center", r, r, m, m)
    for i, x, y, sx, sy, a in (("topleft", 0, 0, 1, 1, .72), ("topright", N, 0, -1, 1, .44), ("bottomleft", 0, N, 1, -1, .32), ("bottomright", N, N, -1, -1, .48)):
        q = f"M0 {r}A{r} {r} 0 0 1 {r} 0V{r}Z"
        s.append(f'<g id="{i}"><g transform="translate({x} {y}) scale({sx} {sy})"><path d="{q}" {fill}/><path d="{q}" {sheen}/>'
                 f'<path d="M0 {r}A{r} {r} 0 0 1 {r} 0V1A{r-1} {r-1} 0 0 0 1 {r}Z" {lit(a)}/></g></g>')
    M = N + 10                       # solid copy: only shapes the blur behind the glass
    for i, x, y, w, h in (("top", r, 0, m, r), ("bottom", r, N - r, m, r), ("left", 0, r, r, m), ("right", N - r, r, r, m), ("center", r, r, m, m)):
        s.append(f'<rect id="mask-{i}" x="{x}" y="{y+M}" width="{w}" height="{h}"/>')
    for i, x, y, sx, sy in (("topleft", 0, 0, 1, 1), ("topright", N, 0, -1, 1), ("bottomleft", 0, N, 1, -1), ("bottomright", N, N, -1, -1)):
        s.append(f'<g id="mask-{i}"><path transform="translate({x} {y+M}) scale({sx} {sy})" d="M0 {r}A{r} {r} 0 0 1 {r} 0V{r}Z"/></g>')
    if bar:                          # the bar along the top edge: square, clearest of all
        k, Y = 6, 2 * M
        for pre, how in (("north-", None), ("north-mask-", 'fill="#000"')):
            for i, x, y, w, h in (("topleft", 0, 0, k, k), ("top", k, 0, 60, k), ("topright", 60 + k, 0, k, k), ("left", 0, k, k, 30), ("center", k, k, 60, 30), ("right", 60 + k, k, k, 30),
                                  ("bottomleft", 0, 30 + k, k, k), ("bottom", k, 30 + k, 60, k), ("bottomright", 60 + k, 30 + k, k, k)):
                body = rect(x, y + Y, w, h, how or f'fill="{b}" fill-opacity="{round(alpha * .45, 2)}"')
                if not how and i.startswith("bottom"): body += rect(x, y + Y + k - 1, w, 1, lit(.05))
                s.append(f'<g id="{pre}{i}">{body}</g>')
            Y += 60
        for i, w, h in (("top", 9, 1), ("bottom", 9, 2), ("left", 8, 9), ("right", 8, 9)): s.append(rect(130, 10 * len(s), w, h, 'fill="none"').replace("<rect", f'<rect id="north-hint-{i}-margin"'))
    for i, w, h in (("top", 9, pad), ("bottom", 9, pad), ("left", pad, 9), ("right", pad, 9)):
        s.append(f'<rect id="hint-{i}-margin" x="130" y="{10 * len(s)}" width="{w}" height="{h}" fill="none"/>')
    return "".join(s) + "</svg>"
T = root / "usr/share/plasma/desktoptheme/tessera"; (root / "usr/share/color-schemes").mkdir(parents=True, exist_ok=True)
for sub, k in (("", 0), ("translucent/", -.06), ("solid/", 1)):
    for f, a, r, p in (("widgets/panel-background", .16, 28, 5), ("dialogs/background", .42, 28, 8), ("widgets/tooltip", .60, 14, 6), ("widgets/background", .24, 28, 9)):
        d = T / f"{sub}{f}.svg"; d.parent.mkdir(parents=True, exist_ok=True)
        # "solid" is what Plasma uses next to maximized windows, where text needs more backing.
        a_ = {1: .78}.get(k, round(a + k, 2)); art = frame(a_, 12 if "panel" in f else r, p, bar="panel" in f)
        if "panel" in f:                 # small corners keep the top bar slim; the dock gets its own set, round enough for a pill
            dock = frame(a_, r, p); dock = dock[dock.index("</defs>") + 7:-6].replace('id="', 'id="south-')
            art = art.replace('width="160"', 'width="400"').replace('0 0 160 700', '0 0 400 700')[:-6] + f'<g transform="translate(200 0)">{dock}</g></svg>'
        d.write_text(art)

# Window frame (Aurorae): round glass buttons on the left.
D = root / "usr/share/aurorae/themes/TesseraGlass"; D.mkdir(parents=True, exist_ok=True)
def deco(bg, op, rim):
    r, t = 16, 34; W = 100; m = W - 2 * r
    f = f'fill="{bg}" fill-opacity="{op}"'; w = f'fill="#fff" fill-opacity="{rim}"'
    return (f'<g id="PRE-top"><rect x="{r}" y="0" width="{m}" height="{t}" {f}/><rect x="{r}" y="0" width="{m}" height="1" {w}/></g>'
            f'<g id="PRE-topleft"><path d="M0 {t}V{r}A{r} {r} 0 0 1 {r} 0V{t}Z" {f}/><path d="M0 {r}A{r} {r} 0 0 1 {r} 0V1A{r-1} {r-1} 0 0 0 1 {r}Z" {w}/></g>'
            f'<g id="PRE-topright"><path d="M{W} {t}V{r}A{r} {r} 0 0 0 {W-r} 0V{t}Z" {f}/><path d="M{W} {r}A{r} {r} 0 0 0 {W-r} 0V1A{r-1} {r-1} 0 0 1 {W-1} {r}Z" {w}/></g>'
            # as wide as the corners, or Plasma squeezes the round corners flat
            f'<g id="PRE-left"><rect x="0" y="{t}" width="{r}" height="40" {f}/><rect x="0" y="{t}" width="1" height="40" {w}/></g><g id="PRE-right"><rect x="{W-r}" y="{t}" width="{r}" height="40" {f}/><rect x="{W-1}" y="{t}" width="1" height="40" {w}/></g>'
            f'<rect id="PRE-center" x="{r}" y="{t}" width="{m}" height="40" {f}/>'
            f'<rect id="PRE-bottom" x="{r}" y="{t+40}" width="{m}" height="1" {w}/><rect id="PRE-bottomleft" x="0" y="{t+40}" width="{r}" height="1" {w}/><rect id="PRE-bottomright" x="{W-r}" y="{t+40}" width="{r}" height="1" {w}/>')
def at(y, g): return f'<g transform="translate(0 {y})">{g}</g>'
(D / "decoration.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="400">' + "".join(
    at(i * 90, deco(*a).replace("PRE", n))
    for i, (n, a) in enumerate((("decoration", ("#101a33", .84, .34)), ("decoration-inactive", ("#0d1428", .72, .16)), ("decoration-maximized", ("#0a0e1c", .94, 0)), ("decoration-maximized-inactive", ("#0a0e1c", .9, 0))))) + "</svg>")
signs = {"close": "M8.6 8.6L13.4 13.4M13.4 8.6L8.6 13.4", "minimize": "M7.9 11H14.1", "maximize": "M11 7.9V14.1M7.9 11H14.1", "restore": "M8 11H14"}
tone = {"close": "#ff7a6b", "minimize": "#ffc861", "maximize": "#43e0c0", "restore": "#43e0c0"}
for n, sign in signs.items():
    def disc(state, c, a, show):
        return (f'<g id="{state}-center"><rect width="22" height="22" fill="#fff" fill-opacity=".004"/><circle cx="11" cy="11" r="7" fill="{c}" fill-opacity="{a}"/><path d="M5 9A6.4 6.4 0 0 1 17 9A9 5 0 0 0 5 9Z" fill="#fff" fill-opacity=".34"/>'
                f'<circle cx="11" cy="11" r="6.6" fill="none" stroke="#fff" stroke-opacity=".4" stroke-width=".8"/>' + (f'<path d="{sign}" stroke="#1a1020" stroke-width="1.6" stroke-linecap="round"/>' if show else "") + "</g>")
    (D / f"{n}.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="22" height="140">' + "".join(f'<g transform="translate(0 {i * 24})">{g}</g>' for i, g in enumerate((
        disc("active", tone[n], .95, False), disc("hover", tone[n], 1, True), disc("pressed", tone[n], .7, True), disc("inactive", "#9fb0cc", .45, False), disc("deactivated", "#9fb0cc", .2, False)))) + "</svg>")

# Colour schemes: Breeze Dark structure, our colours.
base = (Path(__file__).parent / "BreezeDark.colors").read_text()   # from KDE Breeze, LGPL
for name, sel, glow, link in (("Cyan", "0,116,152", "40,225,255", "120,190,255"), ("Violet", "104,66,214", "176,124,255", "150,190,255"), ("Ember", "172,78,14", "255,160,70", "255,190,120")):
    sets = {"View": ("8,12,24", "14,20,38"), "Window": ("12,17,33", "18,25,46"), "Button": ("22,31,56", "30,42,74"), "Tooltip": ("12,17,33", "18,25,46"),
            "Header": ("10,14,28", "12,17,33"), "Header][Inactive": ("10,14,28", "12,17,33"), "Complementary": ("8,12,24", "14,20,38"), "Selection": (sel, sel)}
    lines, sec = [], ""
    for l in base.splitlines():
        if m := re.match(r"\[(.+)\]$", l): sec = m[1]
        k, _, _v = l.partition("="); c = sets.get(sec.removeprefix("Colors:")) if sec.startswith("Colors:") else None
        if c:
            l = {"BackgroundNormal": f"{k}={c[0]}", "BackgroundAlternate": f"{k}={c[1]}", "DecorationFocus": f"{k}={glow}", "DecorationHover": f"{k}={glow}",
                 "ForegroundNormal": f"{k}={'255,255,255' if sec.endswith('Selection') else '218,230,246'}", "ForegroundInactive": f"{k}={'225,235,250' if sec.endswith('Selection') else '146,162,190'}",
                 "ForegroundActive": f"{k}={'255,255,255' if sec.endswith('Selection') else glow}", "ForegroundLink": f"{k}={'255,255,255' if sec.endswith('Selection') else link}"}.get(k, l)
        elif sec == "WM":
            l = {"activeBackground": f"{k}=10,14,28", "inactiveBackground": f"{k}=12,17,33", "activeForeground": f"{k}=232,242,255", "inactiveForeground": f"{k}=130,146,176"}.get(k, l)
        elif sec == "General" and k in ("ColorScheme", "Name"): l = f"{k}=Tessera{name}" if k == "ColorScheme" else f"{k}=Tessera {name}"
        elif sec == "General" and k.startswith("Name["): continue
        lines.append(l)
    (root / f"usr/share/color-schemes/Tessera{name}.colors").write_text("\n".join(lines) + "\n")
