import QtQuick
import org.kde.plasma.plasmoid

// Shows a still picture, then fades into the live scene. It drifts for a while after you
// arrive or uncover the desktop, then eases to a stop, so a resting PC does no drawing at all.
// On the lock screen it keeps moving slowly: that is the screensaver.
WallpaperItem {
    id: root
    readonly property string glow: root.configuration.Glow || "cyan"
    readonly property var hues: ({
        cyan: ["#28e1ff", "#8c54ff", "#ffaa50"], violet: ["#aa64ff", "#ff46be", "#50e6ff"], ember: ["#ff8c3c", "#eb325a", "#50dcff"]
    })[glow] ?? ["#28e1ff", "#8c54ff", "#ffaa50"]
    readonly property string scene: root.configuration.Scene || "glass"
    readonly property bool always: root.configuration.Always === true
    property bool ready: false
    property bool tooSlow: false
    property int lines: 1200                    // drawn height; a slow PC gets fewer for its screensaver, and none on the desktop
    property int covering: 0
    readonly property bool live: (root.configuration.Animate || always) && scene !== "solid" && ready && !tooSlow

    Rectangle { anchors.fill: parent; color: ({ cyan: "#0d2233", violet: "#1c1433", ember: "#2b1517" })[root.glow] ?? "#0d2233" }
    Image {
        anchors.fill: parent; visible: root.scene !== "solid"
        source: root.scene === "solid" ? "" : `file:///usr/share/wallpapers/Tessera/contents/${root.scene === "horizon" ? "glow" : "glass"}/${root.glow}.jpg`
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    Timer { interval: root.always ? 1200 : 12000; running: true; onTriggered: root.ready = true }

    Loader {
        anchors.fill: parent
        active: root.live
        sourceComponent: Item {
            id: stage
            opacity: 0
            Component.onCompleted: { opacity = 1; wake() }
            Behavior on opacity { NumberAnimation { duration: 1500 } }
            ShaderEffect {
                id: fx
                anchors.fill: parent
                property real iTime: 40
                property vector2d iRes: Qt.vector2d(layer.textureSize.width, layer.textureSize.height)
                property color hueA4: root.hues[0]
                property color hueB4: root.hues[1]
                property color spark4: root.hues[2]
                blending: false
                fragmentShader: root.scene === "horizon" ? "scene.frag.qsb" : "glass.frag.qsb"
                // Never draws more lines than needed, so 4K screens stay cool.
                layer.enabled: true
                layer.smooth: true
                layer.textureSize: { const k = Math.min(1, root.lines / Math.max(1, height)); return Qt.size(Math.round(width * k), Math.round(height * k)) }
            }
            property real pace: 0
            NumberAnimation on pace { id: ease; running: false; to: 0; duration: 6000; easing.type: Easing.OutCubic }
            Timer { id: calm; interval: 25000; onTriggered: if (!root.always) ease.restart() }
            function wake() { ease.stop(); pace = 1; calm.restart() }
            Connections { target: root; function onCoveringChanged() { if (root.covering === 0) stage.wake() } }
            Timer { interval: 33; repeat: true; running: root.covering === 0 && stage.pace > .002; onTriggered: fx.iTime += 0.033 * stage.pace }
            FrameAnimation {
                id: probe
                running: root.covering === 0 && currentFrame < 60
                onTriggered: if (currentFrame === 45 && elapsedTime / 45 > 0.05) { if (root.always) root.lines = 400; else root.tooSlow = true }
            }
        }
    }

    Loader { active: !root.always; source: "Covering.qml"; onLoaded: item.wall = root }      // no windows to watch on the lock screen
}
