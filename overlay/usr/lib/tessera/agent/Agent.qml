import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell

// Three small windows float over the desktop: the vortex, its card, and the pointer it guides with.
// None of them covers the screen, so games and video keep running at full speed.
// Each monitor has its own set, because such a window belongs to one monitor for life; only the set in use is shown.
Instantiator {
    id: all
    model: Qt.application.screens
    readonly property var home: { const p = agent.spot, l = Qt.application.screens; return l.find(s => p.x >= s.virtualX && p.x < s.virtualX + s.width && p.y >= s.virtualY && p.y < s.virtualY + s.height) ?? l[0] }

    component Overlay: Window {
        property real px: 0
        property real py: 0
        color: "transparent"; flags: Qt.FramelessWindowHint
        property var on
        screen: on
        LayerShell.Window.screen: agent.monitor(on.name)
        LayerShell.Window.layer: LayerShell.Window.LayerOverlay
        LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorLeft
        LayerShell.Window.exclusionZone: -1
        LayerShell.Window.scope: "tessera-agent"
        LayerShell.Window.activateOnShow: false
        LayerShell.Window.margins.left: Math.round(px - on.virtualX)
        LayerShell.Window.margins.top: Math.round(py - on.virtualY)
    }

    component Pill: QQC2.AbstractButton {
        id: pill
        property bool strong: false
        implicitHeight: 40; implicitWidth: lab.implicitWidth + 32; opacity: enabled ? 1 : .45
        background: Rectangle { radius: 20; color: pill.strong ? (pill.down ? "#1c62d6" : "#2f7dff") : (pill.down ? "#50ffffff" : pill.hovered ? "#3cffffff" : "#28ffffff"); border { width: 1; color: "#40ffffff" } }
        contentItem: Text { id: lab; text: pill.text; color: "white"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font { pixelSize: 14; weight: Font.DemiBold } }
    }

    delegate: QtObject {
        id: root
        required property var modelData
        readonly property bool here: all.home === modelData || all.home?.name === modelData.name
        readonly property real inch: Math.max(72, Math.min(200, modelData.pixelDensity * 25.4))
        readonly property real full: Math.round(Math.max(96, Math.min(230, inch * 1.5)))
        readonly property real size: agent.small && !agent.busy && !agent.listening && !card.visible && !hover.hovered ? Math.round(full * .56) : full
        readonly property var area: agent.area                       // x, y, w, h of the usable part of this monitor
        readonly property bool awake: agent.busy || agent.listening || card.visible || hover.hovered || mark.visible

        readonly property Window w1: Overlay {
            on: root.modelData; id: orbWin
            flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
            title: "Vortex"; visible: agent.shown && root.here
            width: root.full; height: root.full
            px: agent.spot.x - width / 2; py: agent.spot.y - height / 2
            LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
            Behavior on px { enabled: orbWin.visible; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Behavior on py { enabled: orbWin.visible; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            ShaderEffect {
                id: fx
                anchors.centerIn: parent; width: Math.min(root.full, root.size * (agent.listening ? .80 + .20 * agent.level : 1)); height: width
                opacity: root.awake ? 1 : agent.small ? .62 : .92
                Behavior on width { NumberAnimation { duration: agent.listening ? 70 : 260; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 260 } }
                property real t: 0
                property real busy: agent.busy || agent.listening ? 1 : 0
                property color tone: agent.waiting ? "#ffb14a" : agent.listening ? "#25d0ff" : Qt.color("#1f7bff")
                Behavior on busy { NumberAnimation { duration: 500 } }
                Behavior on tone { ColorAnimation { duration: 300 } }
                fragmentShader: "vortex.frag.qsb"
                // Smooth while it works; a slow, cheap drift while it rests; frozen when nothing is happening for a while.
                FrameAnimation { running: orbWin.visible && root.awake; onTriggered: fx.t += Math.min(.05, frameTime) * (1 + 2.6 * fx.busy) }
                Timer { interval: 100; repeat: true; running: orbWin.visible && !root.awake && !agent.asleep; onTriggered: fx.t += .06 }
            }
            HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
            TapHandler { longPressThreshold: .35; onTapped: agent.toggle(); onLongPressed: agent.talk(); onPressedChanged: if (!pressed) agent.hush() }
            TapHandler { acceptedButtons: Qt.RightButton; onTapped: agent.hideFor() }
            DragHandler { target: null; onActiveChanged: if (!active) agent.dropped(centroid.scenePosition.x - centroid.scenePressPosition.x, centroid.scenePosition.y - centroid.scenePressPosition.y) }
        }

        readonly property Window w2: Overlay {
            on: root.modelData; id: card
            title: "Vortex card"; visible: agent.open && root.here
            width: Math.min(400, root.area[2] - 24); height: Math.min(box.implicitHeight + 28, 520)
            readonly property bool left: agent.spot.x > root.area[0] + root.area[2] / 2
            px: Math.max(root.area[0] + 12, Math.min(root.area[0] + root.area[2] - width - 12, left ? agent.spot.x - root.full / 2 - width - 6 : agent.spot.x + root.full / 2 + 6))
            py: Math.max(root.area[1] + 12, Math.min(root.area[1] + root.area[3] - height - 12, agent.spot.y + root.full / 2 - height))
            LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand
            LayerShell.Window.activateOnShow: true
            onVisibleChanged: if (visible) { ask.forceActiveFocus(); ask.selectAll() }
            Rectangle {                                     // glass
                anchors.fill: parent; radius: 26
                gradient: Gradient { GradientStop { position: 0; color: "#d8142038" } GradientStop { position: 1; color: "#e60b1224" } }
                border { width: 1; color: "#5cffffff" }
                Rectangle { anchors { fill: parent; margins: 1 } radius: 25; color: "transparent"; border { width: 1; color: "#14ffffff" } }
            }
            ColumnLayout {
                id: box
                anchors { fill: parent; margins: 14 } spacing: 10
                QQC2.ScrollView {
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: Math.min(reply.implicitHeight, 330); visible: agent.reply.length > 0
                    contentWidth: availableWidth
                    QQC2.Label { id: reply; width: parent.width; text: agent.reply; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: "#eaf3ff"; font.pixelSize: 15; lineHeight: 1.15 }
                }
                Repeater {
                    model: agent.fileList
                    delegate: QQC2.ItemDelegate {
                        required property string modelData
                        Layout.fillWidth: true; text: modelData.split("/").pop(); QQC2.ToolTip.text: modelData; QQC2.ToolTip.visible: hovered; onClicked: agent.openFile(modelData)
                    }
                }
                ColumnLayout {                              // permission
                    visible: agent.waiting; spacing: 8; Layout.fillWidth: true
                    QQC2.Label { text: agent.question; textFormat: Text.PlainText; wrapMode: Text.Wrap; Layout.fillWidth: true; color: "#ffd79a"; font { pixelSize: 15; weight: Font.DemiBold } }
                    Rectangle {
                        visible: agent.detail.length > 0; Layout.fillWidth: true; implicitHeight: Math.min(150, d.implicitHeight + 16); radius: 12; color: "#70000000"; clip: true
                        Flickable { anchors { fill: parent; margins: 8 } contentHeight: d.implicitHeight
                            Text { id: d; width: parent.width; text: agent.detail; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; color: "#e6eefc"; font { family: "JetBrains Mono"; pixelSize: 13 } } }
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Pill { text: "Don't allow"; Layout.fillWidth: true; onClicked: agent.answer(false) }
                        // Only a real press on this button counts, and not in the first moment, so a stray click or key can't approve anything.
                        Pill { text: "Allow once"; strong: true; Layout.fillWidth: true; focusPolicy: Qt.NoFocus; enabled: agent.canAllow; onClicked: agent.answer(true) }
                    }
                }
                QQC2.Label { visible: agent.heard.length > 0 && !agent.waiting; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: "“" + agent.heard + "”"; color: "#8fc4ff"; font { pixelSize: 14; italic: true } }
                ColumnLayout {
                    visible: agent.needVoice; Layout.fillWidth: true; spacing: 8
                    QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; color: "#eaf3ff"; font.pixelSize: 15; text: agent.getting > 0 ? "Getting voice ready… " + Math.round(agent.getting * 100) + "%" : "To hear you, I need one download (148 MB). After that, your voice never leaves this PC." }
                    Pill { visible: agent.getting === 0; text: "Download voice"; strong: true; Layout.fillWidth: true; onClicked: agent.getVoice() }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 8; visible: !agent.waiting
                    QQC2.TextField {
                        id: ask
                        Layout.fillWidth: true; implicitHeight: 42; leftPadding: 16; rightPadding: 16; enabled: !agent.busy; maximumLength: 2000
                        placeholderText: agent.busy ? "Working…" : "Ask, or hold Meta+Z to talk"; color: "#fff"; placeholderTextColor: "#9db2d2"; font.pixelSize: 15
                        background: Rectangle { radius: 21; color: "#26ffffff"; border { width: 1; color: ask.activeFocus ? "#7fb4ff" : "#30ffffff" } }
                        onAccepted: if (text.trim()) { agent.submit(text); text = "" }
                        Keys.onEscapePressed: agent.busy ? agent.stop() : agent.toggle()
                        Keys.onUpPressed: text = agent.last
                    }
                    Pill { text: "Stop"; visible: agent.busy; onClicked: agent.stop() }
                }
                RowLayout {
                    Layout.fillWidth: true; visible: !agent.waiting && !agent.busy
                    QQC2.Label { text: agent.brain === "claude" ? "Harder requests go to Claude, with the text on screen" : "Everything stays on this PC"; color: "#8ea4c6"; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                    QQC2.Switch {
                        id: sw; text: "Claude"; visible: agent.hasClaude; checked: agent.brain === "claude"; onToggled: agent.setBrain(checked ? "claude" : "local"); font.pixelSize: 12; padding: 0; spacing: 8
                        indicator: Rectangle {
                            implicitWidth: 40; implicitHeight: 24; radius: 12; y: (sw.height - height) / 2; color: sw.checked ? "#2f7dff" : "#33ffffff"; border { width: 1; color: "#40ffffff" }
                            Rectangle { width: 18; height: 18; radius: 9; y: 3; x: sw.checked ? 19 : 3; color: "white"; Behavior on x { NumberAnimation { duration: 140 } } }
                        }
                        contentItem: Text { text: sw.text; color: "#c6d6ee"; font: sw.font; leftPadding: 48; verticalAlignment: Text.AlignVCenter }
                    }
                }
            }
        }
        // Its own pointer: glides to a thing and rings it.
        readonly property Window w3: Overlay {
            on: root.modelData; id: mark
            title: "Vortex pointer"; visible: agent.pointing && root.here
            flags: Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
            width: 260; height: 150
            px: agent.target.x - 40; py: agent.target.y - 40
            LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
            Behavior on px { enabled: mark.visible; NumberAnimation { duration: 480; easing.type: Easing.InOutCubic } }
            Behavior on py { enabled: mark.visible; NumberAnimation { duration: 480; easing.type: Easing.InOutCubic } }
            Rectangle {
                x: 40 - width / 2; y: 40 - height / 2; width: 24; height: 24; radius: width / 2; color: "transparent"; border { width: 3; color: "#4b9bff" }
                SequentialAnimation on width { running: mark.visible; loops: Animation.Infinite; NumberAnimation { from: 24; to: 76; duration: 900; easing.type: Easing.OutCubic } }
                opacity: 1.35 - width / 76; onWidthChanged: height = width
            }
            Canvas {
                x: 38; y: 38; width: 44; height: 50
                onPaint: { const g = getContext("2d"); g.reset(); g.beginPath(); g.moveTo(3, 3); g.lineTo(3, 38); g.lineTo(12.5, 29.5); g.lineTo(19, 44); g.lineTo(26, 41); g.lineTo(19.5, 27); g.lineTo(32, 26); g.closePath()
                           const f = g.createLinearGradient(0, 0, 30, 44); f.addColorStop(0, "#9fe2ff"); f.addColorStop(1, "#1766ff"); g.fillStyle = f; g.fill(); g.lineWidth = 2.4; g.lineJoin = "round"; g.strokeStyle = "#ffffff"; g.stroke() }
            }
            Rectangle {
                visible: agent.label.length > 0; x: 78; y: 74; radius: 14; color: "#e60f1b33"; border { width: 1; color: "#66ffffff" } width: Math.min(178, lt.implicitWidth + 24); height: 30
                Text { id: lt; anchors { fill: parent; leftMargin: 12; rightMargin: 12 } verticalAlignment: Text.AlignVCenter; text: agent.label; textFormat: Text.PlainText; elide: Text.ElideRight; color: "white"; font.pixelSize: 13 }
            }
        }
    }
}
