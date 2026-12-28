"""The tools a model is offered."""
S = lambda **p: {"type": "object", "properties": {k: v for k, v in p.items()}, "required": [k for k, v in p.items() if not v.pop("opt", False)]}
T = lambda d, **k: {"type": "string", "description": d, **k}
N = lambda d, **k: {"type": "integer", "description": d, **k}
SPEC = [
    ("look", "Read the front window: its title, the other windows, and numbered buttons, links and fields. Use before clicking.", S()),
    ("click", "Click something in the front window by its number from look, by its text, or at x,y.", S(id=N("number from look", opt=True), text=T("visible name", opt=True), x=N("", opt=True), y=N("", opt=True), button=T("", enum=["left", "right"], opt=True), double={"type": "boolean", "opt": True})),
    ("type_text", "Type text into the focused field, or into field id first.", S(text=T("text"), id=N("field number", opt=True))),
    ("press_key", "Press a key or shortcut, like enter or ctrl+c.", S(keys=T("keys joined with +"))),
    ("scroll", "Scroll the front window.", S(direction=T("", enum=["up", "down"]), amount=N("clicks, 1 to 30", opt=True))),
    ("open", "Open an app by name, a web address, or a file or folder path.", S(target=T("app, address or path"))),
    ("window", "Manage a window. Without title it is the front one.", S(action=T("", enum=["activate", "close", "minimize", "maximize", "fullscreen", "left", "right"]), title=T("part of its title or app name", opt=True))),
    ("system", "Change a setting.", S(action=T("", enum=["volume_up", "volume_down", "volume_set", "mute", "unmute", "brightness_up", "brightness_down", "play_pause", "next", "previous", "lock",
                                                         "wifi_on", "wifi_off", "bluetooth_on", "bluetooth_off", "airplay_on", "airplay_off", "glow", "background", "screenshot", "backup", "show_desktop"]), value={"description": "percent; glow: cyan/violet/ember; background: glass/horizon/solid", "opt": True})),
    ("web_search", "Search the web in the browser.", S(query=T("words"))),
    ("find_files", "Find the person's files by name.", S(query=T("part of the name"))),
    ("point_at", "Show the person where something is with the glowing pointer, without clicking it.", S(text=T("visible name", opt=True), id=N("number from look", opt=True))),
    ("screenshot", "See the front window as a picture. Slower than look; use it when look is not enough.", S()),
    ("run_command", "Run a shell command as the person. They must approve it each time. Never use sudo.", S(command=T("bash command"))),
]
