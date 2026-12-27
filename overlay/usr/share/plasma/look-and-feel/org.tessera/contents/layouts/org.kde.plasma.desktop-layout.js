// Slim bar on top, floating dock below.
var bar = new Panel
bar.location = "top"
bar.height = 2 * Math.ceil(gridUnit * 1.6 / 2)
bar.floating = false
var menu = bar.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "tessera")
menu.currentConfigGroup = ["Shortcuts"]
menu.writeConfig("global", "Alt+F1")
menu.reloadConfig()
bar.addWidget("org.kde.plasma.appmenu")
bar.addWidget("org.kde.plasma.panelspacer")
var clock = bar.addWidget("org.kde.plasma.digitalclock")
clock.currentConfigGroup = ["Appearance"]
clock.writeConfig("dateDisplayFormat", 1)   // date next to the time
clock.writeConfig("autoFontAndSize", false)
clock.writeConfig("fontFamily", "Inter Variable")
clock.writeConfig("fontSize", 10)
clock.writeConfig("fontWeight", 500)
clock.reloadConfig()
bar.addWidget("org.kde.plasma.panelspacer")
bar.addWidget("org.kde.plasma.systemtray")

var dock = new Panel
dock.location = "bottom"
dock.height = 2 * Math.ceil(gridUnit * 3.4 / 2)
dock.lengthMode = "fit"
dock.alignment = "center"
dock.floating = true
dock.hiding = "dodgewindows"
var tasks = dock.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
tasks.writeConfig("launchers", [
    "applications:firefox.desktop", "applications:org.kde.dolphin.desktop",
    "applications:org.kde.konsole.desktop", "applications:org.kde.kate.desktop",
    "applications:tessera-link.desktop", "applications:tessera-setup.desktop"])
tasks.reloadConfig()

var all = desktopsForActivity(currentActivity())
for (var i = 0; i < all.length; i++) {
    all[i].wallpaperPlugin = "org.tessera.flow"
    var g = screenGeometry(all[i].screen)
    if (g && all[i].screen === 0) {
        var w = Math.min(Math.round(g.width * 0.46), 1000), h = Math.round(w * 0.52)
        all[i].addWidget("org.tessera.hud", Math.round((g.width - w) / 2), Math.round(g.height * 0.10), w, h)
    }
}

// Set the menu icon again at the very end: the menu saves its own defaults while it starts.
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "tessera")
menu.reloadConfig()
