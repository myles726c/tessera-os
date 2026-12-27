import QtQuick
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager

// Shows a still picture, then fades into the live scene. It drifts for a while after you
// arrive or uncover the desktop, then eases to a stop, so a resting PC does no drawing at all.
WallpaperItem {
    id: root
    readonly property string glow: root.configuration.Glow || "cyan"
    readonly property var hues: ({
        cyan: ["#28e1ff", "#8c54ff", "#ffaa50"], violet: ["#aa64ff", "#ff46be", "#50e6ff"], ember: ["#ff8c3c", "#eb325a", "#50dcff"]
    })[glow] ?? ["#28e1ff", "#8c54ff", "#ffaa50"]
    property bool ready: false
    property bool tooSlow: false
    property int covering: 0
    readonly property bool live: root.configuration.Animate && ready && !tooSlow

    Image {
        anchors.fill: parent
        source: `file:///usr/share/wallpapers/Tessera/contents/glow/${root.glow}.jpg`
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    Timer { interval: 12000; running: true; onTriggered: root.ready = true }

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
                fragmentShader: "scene.frag.qsb"
                // Draw at up to 1200 lines so 4K screens stay cool.
                layer.enabled: true
                layer.smooth: true
                layer.textureSize: { const k = Math.min(1, 1200 / Math.max(1, height)); return Qt.size(Math.round(width * k), Math.round(height * k)) }
            }
            property real pace: 0
            NumberAnimation on pace { id: ease; running: false; to: 0; duration: 6000; easing.type: Easing.OutCubic }
            Timer { id: calm; interval: 25000; onTriggered: ease.restart() }
            function wake() { ease.stop(); pace = 1; calm.restart() }
            Connections { target: root; function onCoveringChanged() { if (root.covering === 0) stage.wake() } }
            Timer { interval: 33; repeat: true; running: root.covering === 0 && stage.pace > .002; onTriggered: fx.iTime += 0.033 * stage.pace }
            FrameAnimation {
                id: probe
                running: root.covering === 0 && currentFrame < 60
                onTriggered: if (currentFrame === 45 && elapsedTime / 45 > 0.05) root.tooSlow = true
            }
        }
    }

    TaskManager.TasksModel { id: tasks; groupMode: TaskManager.TasksModel.GroupDisabled }
    Instantiator {
        model: tasks
        delegate: QtObject {
            required property var model
            readonly property bool covers: (model.IsMaximized || model.IsFullScreen) && !model.IsMinimized
            onCoversChanged: root.covering += covers ? 1 : -1
            Component.onDestruction: if (covers) root.covering -= 1
        }
    }
}
