import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.ksysguard.sensors as Sensors

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    property date now: new Date()
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: root.now = new Date() }

    fullRepresentation: Item {
        id: hud
        readonly property real u: Math.min(width / 640, height / 330)
        readonly property color glow: Kirigami.Theme.focusColor
        Layout.preferredWidth: 640; Layout.preferredHeight: 330
        Layout.minimumWidth: 320; Layout.minimumHeight: 165

        component Ring: Item {
            id: ring
            property string label
            property string sensor
            readonly property real val: Math.max(0, Math.min(1, (Number(s.value) || 0) / 100))
            property real shown: val
            Behavior on shown { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            width: 92 * hud.u; height: width
            Sensors.Sensor { id: s; sensorId: ring.sensor; updateRateLimit: 1500 }
            visible: s.status !== Sensors.Sensor.Unknown || s.value !== undefined
            Shape {
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                ShapePath {                                   // tick track
                    strokeColor: Qt.alpha(hud.glow, .28); strokeWidth: 5 * hud.u; fillColor: "transparent"
                    capStyle: ShapePath.FlatCap; strokeStyle: ShapePath.DashLine; dashPattern: [.35, .75]
                    PathAngleArc { centerX: ring.width / 2; centerY: centerX; radiusX: ring.width * .42; radiusY: radiusX; startAngle: 135; sweepAngle: 270 }
                }
                ShapePath {                                   // soft halo
                    strokeColor: Qt.alpha(hud.glow, .22); strokeWidth: 11 * hud.u; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: ring.width / 2; centerY: centerX; radiusX: ring.width * .42; radiusY: radiusX; startAngle: 135; sweepAngle: Math.max(.1, 270 * ring.shown) }
                }
                ShapePath {
                    strokeColor: ring.val > .9 ? "#ff6a5c" : hud.glow; strokeWidth: 4 * hud.u; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: ring.width / 2; centerY: centerX; radiusX: ring.width * .42; radiusY: radiusX; startAngle: 135; sweepAngle: Math.max(.1, 270 * ring.shown) }
                }
            }
            Text { anchors.centerIn: parent; text: Math.round(ring.val * 100); color: "#f2faff"; font { family: "Jura"; weight: Font.DemiBold; pixelSize: 25 * hud.u } }
            Text { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 2 * hud.u } text: ring.label; color: "#c3d3ea"; font { family: "Jura"; weight: Font.DemiBold; pixelSize: 12 * hud.u } }
        }

        Column {
            anchors.centerIn: parent
            spacing: 6 * hud.u
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatTime(root.now, Qt.locale().timeFormat(Locale.ShortFormat).includes("AP") ? "h:mm" : "HH:mm")
                color: "#f4fbff"
                font { family: "Jura"; weight: Font.Light; pixelSize: 136 * hud.u; letterSpacing: 4 * hud.u }
                style: Text.Outline; styleColor: Qt.alpha(hud.glow, .16)
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.now.toLocaleDateString(Qt.locale(), "dddd, d MMMM")
                color: "#d3e2f5"
                font { family: "Jura"; weight: Font.Medium; pixelSize: 22 * hud.u; letterSpacing: 1.5 * hud.u }
            }
            Item { width: 1; height: 10 * hud.u }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 26 * hud.u
                Ring { label: "CPU"; sensor: "cpu/all/usage" }
                Ring { label: "Memory"; sensor: "memory/physical/usedPercent" }
                Ring { label: "GPU"; sensor: "gpu/all/usage" }
                Ring { label: "Disk"; sensor: "disk/all/usedPercent" }
            }
        }
    }
}
