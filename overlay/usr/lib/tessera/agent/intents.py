"""Instant commands. Plain requests become actions here in well under a millisecond, with no AI model."""
import re

FOLDERS = ("downloads", "documents", "desktop", "pictures", "music", "videos", "home", "trash")
_FILLER = re.compile(r"^(?:(?:hey|ok|okay|yo)\s+)?(?:vortex|tessera|computer)?[\s,]*(?:(?:can|could|would|will) you\s+)?(?:please\s+)?", re.I)
_END = re.compile(r"(?:\s+(?:please|for me|now|thanks))*[.!?]*$", re.I)
_SPLIT = re.compile(r"\s*(?:,\s*)?\b(?:and then|then)\b\s*|\s+and\s+(?=(?:open|close|play|pause|mute|type|press|scroll|click|turn|set|search|lock|show|minimi[sz]e|maximi[sz]e)\b)", re.I)


def _n(s, default):
    return int(s) if s else default


R = []
def rule(pattern):
    def add(f):
        R.append((re.compile(pattern + r"$", re.I), f)); return f
    return add


rule(r"(?:stop|cancel|never ?mind)")(lambda m: ("stop", {}))
rule(r"(?:volume|sound|turn (?:it|the volume|the sound)) up(?: (?:by )?(\d{1,3})%?)?|(?:louder|turn up the (?:volume|sound))")(lambda m: ("system", {"action": "volume_up", "value": _n(m[1], 10)}))
rule(r"(?:volume|sound|turn (?:it|the volume|the sound)) down(?: (?:by )?(\d{1,3})%?)?|(?:quieter|turn down the (?:volume|sound))")(lambda m: ("system", {"action": "volume_down", "value": _n(m[1], 10)}))
rule(r"(?:set )?(?:the )?volume (?:to |at )?(\d{1,3})\s?(?:%|percent)?")(lambda m: ("system", {"action": "volume_set", "value": min(100, int(m[1]))}))
rule(r"(mute|unmute)(?: (?:it|the sound|the volume))?")(lambda m: ("system", {"action": m[1].lower()}))
rule(r"(?:make (?:it|the screen) )?(brighter|dimmer)|(?:turn )?(?:the )?brightness (up|down)")(lambda m: ("system", {"action": "brightness_up" if (m[1] or m[2]).lower() in ("brighter", "up") else "brightness_down"}))
rule(r"(play|pause|resume)(?: (?:the |my )?(?:music|song|video|it))?")(lambda m: ("system", {"action": "play_pause"}))
rule(r"(?:play (?:the )?)?(next|previous|skip)(?: (?:song|track|one))?")(lambda m: ("system", {"action": "previous" if m[1].lower() == "previous" else "next"}))
rule(r"lock(?: (?:the |my )?(?:screen|computer|pc))?")(lambda m: ("system", {"action": "lock"}))
rule(r"(?:back ?up|save a copy of)(?: (?:my|the))?(?: (?:files|computer|pc|stuff|everything))?")(lambda m: ("system", {"action": "backup"}))
rule(r"(?:connect|link|pair)(?: (?:to )?(?:my|a|the))? (?:phone|iphone|android|mac|macbook)|(?:send|get) (?:photos|files|pictures) (?:to|from) my (?:phone|iphone)")(lambda m: ("open", {"target": "link"}))
rule(r"(?:start|show|turn on) (?:the |my )?screen ?saver")(lambda m: ("system", {"action": "lock"}))
rule(r"(?:change |set |switch )?(?:the |my )?(?:background|wallpaper) (?:to )?(?:the )?(glass|horizon|solid)(?: colou?r)?|(glass|horizon|solid)(?: colou?r)? (?:background|wallpaper)")(lambda m: ("system", {"action": "background", "value": (m[1] or m[2]).lower()}))
rule(r"turn (on|off) (?:the )?(wi-?fi|bluetooth|airplay)|turn (?:the )?(wi-?fi|bluetooth|airplay) (on|off)")(
    lambda m: ("system", {"action": f"{(m[2] or m[3]).lower().replace('-', '')}_{(m[1] or m[4]).lower()}"}))
rule(r"(?:change |set |turn )?(?:the )?(?:glow|colou?r)?\s*(?:to )?(cyan|violet|ember)(?: glow)?")(lambda m: ("system", {"action": "glow", "value": m[1].lower()}))
rule(r"take a (?:screenshot|screen shot|picture of (?:the|my) screen)|screenshot")(lambda m: ("system", {"action": "screenshot"}))
rule(r"show (?:me )?(?:the |my )?desktop")(lambda m: ("system", {"action": "show_desktop"}))
rule(r"(minimi[sz]e|maximi[sz]e|close|full ?screen)(?: (?:this|the|it))?(?: (?:window|app))?")(
    lambda m: ("window", {"action": {"mi": "minimize", "ma": "maximize", "cl": "close", "fu": "fullscreen"}[m[1].lower()[:2]]}))
rule(r"(?:move|put|snap|tile) (?:this|it|the window)(?: window)? (?:to |on )?(?:the )?(left|right)(?: (?:side|half))?")(lambda m: ("window", {"action": m[1].lower()}))
rule(r"(?:open|go to|visit) ((?:https?://)?[\w-]+(?:\.[\w-]+)+(?:/\S*)?)")(lambda m: ("open", {"target": m[1] if "://" in m[1] else "https://" + m[1]}))
rule(r"(?:switch|go|change) to (?:the )?(.+?)(?: window| app)?")(lambda m: ("window", {"action": "activate", "title": m[1]}))
rule(r"(?:close|quit|exit) (?!this\b|it\b|the window\b)(?:the )?(.+?)(?: window| app)?")(lambda m: ("window", {"action": "close", "title": m[1]}))
rule(r"scroll (up|down)(?: (a lot|a little|a bit))?")(lambda m: ("scroll", {"direction": m[1].lower(), "amount": {"a lot": 15}.get((m[2] or "").lower(), 3 if m[2] else 6)}))
rule(r"(?:where(?:'s| is| are)|show me|point (?:to|at)|find) (?:the |my )?(.+?) (?:button|menu|icon|tab|link|setting|option|field|box)")(lambda m: ("point_at", {"text": m[1]}))
rule(r"where(?:'s| is) (?:the )?(.+)")(lambda m: ("point_at", {"text": m[1]}))
rule(r"(?:click|press|tap|hit)(?: on)? (?:the )?(.+?) (?:button|link|tab|icon|menu)")(lambda m: ("click", {"text": m[1]}))
rule(r"click(?: on)? (?:the )?(.+)")(lambda m: ("click", {"text": m[1]}))
rule(r"(?:press|hit) ((?:(?:ctrl|control|alt|shift|meta|super|cmd)\s?[+ ]\s?)*[\w]+)")(lambda m: ("press_key", {"keys": re.sub(r"\s*[+ ]\s*", "+", m[1].lower())}))
rule(r"(?:type|write)(?: out)? [\"“](.+)[\"”]|type (.+)")(lambda m: ("type_text", {"text": m[1] or m[2]}))
rule(r"(?:search|google|look up)(?: (?:the web|online|google))?(?: for)? (.+)")(lambda m: ("web_search", {"query": m[1]}))
rule(r"find (?:the |my |a )?(?:file|files|folder|document|photo|video)s?(?: (?:called|named|about))? (.+)")(lambda m: ("find_files", {"query": m[1]}))
rule(r"(?:open|show|go to) (?:me )?(?:my |the )?(" + "|".join(FOLDERS) + r")(?: folder)?")(lambda m: ("open", {"target": m[1].lower()}))
rule(r"(?:open|launch|start|run) (?:up )?(?:the |my )?(.+?)(?: app)?")(lambda m: ("open", {"target": m[1]}))


def one(text):
    raw = _END.sub("", _FILLER.sub("", text.strip(), count=1)).strip()
    if not raw or len(raw) > 240:
        return None
    for rx, f in R:
        if m := rx.match(raw):
            return f(m)
    return None


def parse(text):
    """A list of (tool, args), or None when this needs a model. All parts must be understood, or none run."""
    if re.match(r"\s*type\b", text, re.I):          # "type a and then b" is text, not two commands
        parts = [text]
    else:
        parts = [p for p in _SPLIT.split(text) if p and p.strip()]
    steps = [one(p) for p in parts]
    return steps if steps and all(steps) else None
