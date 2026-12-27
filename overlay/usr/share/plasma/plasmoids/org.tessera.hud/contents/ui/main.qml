import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

// The time and date, and nothing else. Wakes once a minute.
PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    property date now: new Date()
    Timer { interval: 60050 - (root.now.getSeconds() * 1000 + root.now.getMilliseconds()); running: true; repeat: true; onTriggered: root.now = new Date() }

    fullRepresentation: Item {
        id: hud
        readonly property real u: Math.min(width / 640, height / 330)
        Layout.preferredWidth: 640; Layout.preferredHeight: 330
        Layout.minimumWidth: 240; Layout.minimumHeight: 124
        Column {
            anchors.centerIn: parent
            spacing: -6 * hud.u
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.now.toLocaleDateString(Qt.locale(), "dddd, d MMMM"); color: "#e9f2ff"
                font { family: "Inter Variable"; weight: Font.DemiBold; pixelSize: 23 * hud.u }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatTime(root.now, Qt.locale().timeFormat(Locale.ShortFormat).includes("AP") ? "h:mm" : "HH:mm")
                color: "#c8ffffff"                         // see-through, so the wallpaper glows in the digits
                font { family: "Inter Variable"; weight: Font.Medium; pixelSize: 152 * hud.u; letterSpacing: -5 * hud.u; features: { "tnum": 1 } }
                style: Text.Outline; styleColor: "#2effffff"
            }
        }
    }
}
