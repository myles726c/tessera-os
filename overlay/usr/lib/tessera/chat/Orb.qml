import QtQuick
import org.kde.kirigami as Kirigami

// A hexagon inside turning rings. It speeds up while the AI is thinking.
Item {
    id: orb
    property bool busy: false
    readonly property color glow: Kirigami.Theme.focusColor
    height: width
    component Arcs: Canvas {
        property real reach: .95
        property var at: [0]
        property real span: 1
        property color tone: orb.glow
        anchors.fill: parent
        onToneChanged: requestPaint()
        onPaint: {
            const g = getContext("2d"), m = width / 2; g.reset(); g.lineWidth = Math.max(1.5, width * .025); g.lineCap = "round"; g.strokeStyle = tone
            for (const a of at) { g.beginPath(); g.arc(m, m, m * reach, a, a + span); g.stroke() }
        }
    }
    Arcs { at: [0, 2.1, 4.2]; span: 1.2; RotationAnimator on rotation { from: 0; to: 360; duration: orb.busy ? 1800 : 12000; loops: Animation.Infinite; running: orb.visible } }
    Arcs { reach: .76; at: [0, Math.PI]; span: 1.7; tone: "#a98bff"; RotationAnimator on rotation { from: 360; to: 0; duration: orb.busy ? 1300 : 9000; loops: Animation.Infinite; running: orb.visible } }
    Kirigami.Icon { anchors.centerIn: parent; width: parent.width * .46; height: width; source: "tessera" }
}
