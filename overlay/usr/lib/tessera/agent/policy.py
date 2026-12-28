"""The one gate every action goes through, whoever asked for it: an instant command, the local model or Claude.

Text on the screen can be written by strangers, and a model can be fooled by it. So this file decides from what
an action *does*, never from what a model says about it. Answers are "ok", "ask" (the person must press Allow
on the agent's own card) or "no".
"""
import os, re
from pathlib import Path
from urllib.parse import urlparse

# Places the agent must never act in or read: sign-in, passwords and permission prompts.
OFF_LIMITS = re.compile(r"polkit|kwallet|ksecret|keepass|bitwarden|1password|kscreenlocker|sddm|xdg-desktop-portal|pinentry|ksshaskpass|tessera-agent", re.I)
# Typing here can run programs.
TERMINALS = re.compile(r"konsole|yakuake|xterm|terminal|alacritty|kitty|foot|krunner|wezterm", re.I)
# A new line here is just a new line; in a chat or a web page it can send something.
EDITORS = re.compile(r"^(org\.kde\.)?(kate|kwrite)$|libreoffice-writer|^code$", re.I)
RISKY = re.compile(r"\b(delete|remove|erase|format|wipe|empty|discard|overwrite|reset|uninstall|install|update|send|post|publish|tweet|reply|share|"
                   r"submit|sign|agree|accept|allow|authori[sz]e|grant|approve|confirm|buy|pay|purchase|order|checkout|check out|subscribe|donate|"
                   r"transfer|withdraw|bid|book|restart|reboot|shut ?down|log ?out|sign ?out|unlock|disable|yes)\b", re.I)
SAFE_FIELD = re.compile(r"search|address|url|find|filter|location", re.I)
RUNNABLE = {".desktop", ".sh", ".bash", ".run", ".appimage", ".py", ".jar", ".exe", ".msi", ".deb", ".rpm", ".flatpakref", ".html", ".svg"}
KEYS_OK = {"up", "down", "left", "right", "pageup", "pagedown", "home", "end", "tab", "escape", "esc", "space", "backspace",
           "ctrl+c", "ctrl+a", "ctrl+f", "ctrl+l", "ctrl+t", "ctrl+z", "ctrl+n", "ctrl+plus", "ctrl+minus", "ctrl+tab", "shift+tab",
           "alt+left", "alt+right", "alt+tab", "f5", "f11"}
FREE = {"look", "point_at", "find_files", "scroll", "system", "web_search", "stop", "ask_user", "screenshot"}


def norm_keys(k):
    k = re.sub(r"\s*\+\s*", "+", str(k).strip().lower())
    return "+".join({"control": "ctrl", "cmd": "meta", "super": "meta", "win": "meta", "return": "enter", "del": "delete"}.get(p, p) for p in k.split("+"))


def check(tool, args, ctx):
    """ctx: active (window class), element ({role, name, password} or None), request (what the person typed),
    direct (True when the person gave this exact command, with no model in between)."""
    active, el = ctx.get("active") or "", ctx.get("element")
    direct = ctx.get("direct", False)
    if tool in ("look", "click", "type_text", "press_key", "scroll", "point_at", "screenshot") and OFF_LIMITS.search(active):
        return "no", "This is a password or permission window. Only you can use it."
    if tool in FREE:
        return "ok", ""
    if tool == "run_command":
        return "ask", "Run this command?"
    if tool == "click":
        if el is None:
            return "ask", "I can't tell what is at that spot. Click it?"
        if el.get("password"):
            return "no", "I don't touch password fields."
        if TERMINALS.search(active) and el.get("role") in ("terminal", "text"):
            return "ok", ""
        if RISKY.search(el.get("name") or "") and not direct:
            return "ask", f"Press “{el['name'][:60]}”?"
        if not (el.get("name") or "").strip():
            return "ask", "This button has no name. Press it?"
        return "ok", ""
    if tool == "type_text":
        if el and el.get("password"):
            return "no", "I don't type passwords."
        text = str(args.get("text", ""))
        if TERMINALS.search(active):
            return "ask", "Type this in a terminal? It can run programs."
        if "\n" in text and not direct and not EDITORS.search(active):
            return "ask", "This text presses Enter, which can send it. Go ahead?"
        return "ok", ""
    if tool == "press_key":
        k = norm_keys(args.get("keys", ""))
        if TERMINALS.search(active) and k not in ("up", "down", "left", "right", "pageup", "pagedown"):
            return "ask", f"Press {k} in a terminal?"
        if k in KEYS_OK:
            return "ok", ""
        if k == "enter" and el and SAFE_FIELD.search(el.get("name") or ""):
            return "ok", ""
        return ("ok", "") if direct else ("ask", f"Press {k}?")
    if tool == "window":
        return ("ask", "Close this window?") if args.get("action") == "close" and not direct else ("ok", "")
    if tool == "open":
        t = str(args.get("target", ""))
        if "://" in t or t.startswith(("mailto:", "tel:", "javascript:", "data:", "file:")):
            u = urlparse(t)
            if u.scheme not in ("http", "https") or "@" in u.netloc:
                return "no", "I only open web addresses."
            # A long address can smuggle private text out to a site.
            named = (u.hostname or "").removeprefix("www.") in ctx.get("request", "").lower()
            if not named and len(u.query) + len(u.fragment) + len(u.path) > 80:
                return "ask", f"Open this long address on {u.hostname}?"
            return "ok", ""
        if t.startswith(("/", "~", ".")):
            p = Path(os.path.expanduser(t)).resolve()
            if not p.is_relative_to(Path.home().resolve()):
                return "ask", f"Open {p}?"
            if p.is_file() and (p.suffix.lower() in RUNNABLE or os.access(p, os.X_OK)):
                return "ask", f"{p.name} can run code. Open it?"
        return "ok", ""
    return "no", "That is not something I can do."
