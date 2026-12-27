// Runs inside KWin. Tells the agent which windows exist and where, only when something changes.
const wait = new QTimer(); wait.singleShot = true; wait.interval = 60;
function box(r) { return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; }
let last = null;
function send() {
    const out = [];
    for (const w of workspace.stackingOrder) {
        if (!w.normalWindow && !w.dialog) continue;
        out.push({ id: String(w.internalId), cls: String(w.resourceClass), title: String(w.caption).slice(0, 200), pid: w.pid, box: box(w.frameGeometry),
                   inner: box(w.clientGeometry), active: w === workspace.activeWindow, min: w.minimized, full: w.fullScreen, output: w.output ? w.output.name : "" });
    }
    const a = workspace.activeWindow;
    if (a && a.normalWindow && a.output) last = a.output;              // follow the window in use, also while the agent's card has focus
    else if (!a || !last || !workspace.screens.includes(last)) last = workspace.activeScreen;
    const s = last;
    callDBus("org.tessera.Agent", "/Agent", "org.tessera.Agent", "Windows", JSON.stringify({ windows: out, active: workspace.activeWindow ? String(workspace.activeWindow.resourceClass) : "", activeId: workspace.activeWindow ? String(workspace.activeWindow.internalId) : "", activePid: workspace.activeWindow ? workspace.activeWindow.pid : 0,
        screen: s ? box(s.geometry) : [0, 0, 0, 0], area: box(workspace.clientArea(KWin.MaximizeArea, s, workspace.currentDesktop)) }));
}
wait.timeout.connect(send);
function soon() { if (!wait.active) wait.start(); }
function follow(w) {
    if (!w.normalWindow && !w.dialog) return;
    w.frameGeometryChanged.connect(soon); w.captionChanged.connect(soon); w.minimizedChanged.connect(soon); w.fullScreenChanged.connect(soon);
}
workspace.windowList().forEach(follow);
workspace.windowAdded.connect(w => { follow(w); soon(); });
workspace.windowRemoved.connect(soon);
workspace.windowActivated.connect(soon);
workspace.currentDesktopChanged.connect(soon);
send();
