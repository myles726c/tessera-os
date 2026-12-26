import QtQuick

// Three tiles slide together inside a turning ring while the desktop loads.
Rectangle {
    id: root
    property int stage
    color: "#060912"
    readonly property real u: Math.min(width, height) / 900
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#060912" }
            GradientStop { position: .62; color: "#0a1c34" }
            GradientStop { position: .64; color: "#081224" }
            GradientStop { position: 1; color: "#04060d" }
        }
    }
    Item {
        id: mark
        anchors.centerIn: parent
        width: 190 * root.u; height: width
        property real open: 1
        NumberAnimation on open { from: 1; to: 0; duration: 1100; easing.type: Easing.OutBack }
        Repeater {
            model: [{ a: -90, c: "#e9fbff" }, { a: 30, c: "#28e1ff" }, { a: 150, c: "#7b4dff" }]
            Canvas {
                required property var modelData
                readonly property real r: mark.width * .44
                readonly property real rad: modelData.a * Math.PI / 180
                anchors.fill: parent
                transform: Translate { x: Math.cos(rad) * mark.open * 90 * root.u; y: Math.sin(rad) * mark.open * 90 * root.u }
                opacity: 1 - mark.open * .8
                onPaint: {
                    const g = getContext("2d"), m = width / 2, off = r * .07, s = r * .9
                    g.reset(); g.translate(m + Math.cos(rad) * off, m + Math.sin(rad) * off); g.fillStyle = modelData.c
                    g.beginPath(); g.moveTo(0, 0)
                    for (const d of [-60, 0, 60]) g.lineTo(Math.cos(rad + d * Math.PI / 180) * s, Math.sin(rad + d * Math.PI / 180) * s)
                    g.closePath(); g.fill()
                }
                onWidthChanged: requestPaint()
            }
        }
    }
    Canvas {
        id: ring
        anchors.centerIn: parent
        width: 330 * root.u; height: width
        property real done: Math.min(root.stage, 6) / 6
        Behavior on done { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
        onDoneChanged: requestPaint()
        onPaint: {
            const g = getContext("2d"), m = width / 2; g.reset(); g.lineWidth = 3 * root.u
            g.strokeStyle = "rgba(40,225,255,.16)"; g.beginPath(); g.arc(m, m, m * .94, 0, 7); g.stroke()
            g.strokeStyle = "#28e1ff"; g.beginPath(); g.arc(m, m, m * .94, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * done); g.stroke()
        }
    }
    Canvas {
        anchors.centerIn: parent
        width: 372 * root.u; height: width
        onPaint: {
            const g = getContext("2d"), m = width / 2; g.reset(); g.lineWidth = 2 * root.u; g.strokeStyle = "rgba(170,140,255,.75)"
            for (const a of [0, 2.1, 4.2]) { g.beginPath(); g.arc(m, m, m * .97, a, a + .7); g.stroke() }
        }
        RotationAnimator on rotation { from: 0; to: 360; duration: 7000; loops: Animation.Infinite }
    }
}
