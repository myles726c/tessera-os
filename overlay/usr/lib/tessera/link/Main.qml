import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    title: "Mac Link"
    width: Kirigami.Units.gridUnit * 36; height: Kirigami.Units.gridUnit * 40
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.None
    Connections { target: backend; function onSaid(t) { root.showPassiveNotification(t, 7000) } }

    component Tile: Kirigami.AbstractCard {
        id: tile
        property string icon_; property string head; property string body; property string key
        default property alias more: extra.data
        Layout.fillWidth: true
        contentItem: ColumnLayout {
            spacing: Kirigami.Units.largeSpacing
            RowLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Icon { source: tile.icon_; implicitWidth: 34; implicitHeight: 34 }
                ColumnLayout {
                    spacing: 2; Layout.fillWidth: true
                    Kirigami.Heading { text: tile.head; level: 3; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    QQC2.Label { text: tile.body; wrapMode: Text.Wrap; opacity: .78; Layout.fillWidth: true }
                }
                QQC2.BusyIndicator { running: backend.busy === tile.key && tile.key.length > 0; visible: running; implicitWidth: 28; implicitHeight: 28 }
                QQC2.Switch {
                    visible: tile.key.length > 0 && tile.key !== "share" || backend.state.share === true && tile.key === "share"
                    checked: backend.state[tile.key] === true; enabled: backend.busy === ""
                    Accessible.name: tile.head
                    onToggled: { backend.turn(tile.key, checked); checked = Qt.binding(() => backend.state[tile.key] === true) }
                }
            }
            ColumnLayout { id: extra; Layout.fillWidth: true; visible: children.length > 0 }
        }
    }

    pageStack.initialPage: Kirigami.ScrollablePage {
        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Heading { text: "Use your Mac and this PC together"; level: 1; wrapMode: Text.Wrap; Layout.fillWidth: true }
            QQC2.Label { text: "Both need to be on the same Wi-Fi. Everything here is off until you turn it on, and only works on your home network."; wrapMode: Text.Wrap; opacity: .78; Layout.fillWidth: true; Layout.bottomMargin: 6 }
            Tile {
                icon_: "video-display"; key: "airplay"; head: "AirPlay to this PC"; body: "Show your Mac, iPhone or iPad screen here, or play sound through this PC."
                QQC2.Label { visible: backend.code.length > 0; wrapMode: Text.Wrap; Layout.fillWidth: true; text: "On the Mac: Control Center → Screen Mirroring → Tessera. Code: " + backend.code; font.weight: Font.DemiBold }
            }
            Tile {
                icon_: "folder-remote"; head: "Open files on my Mac"; body: "On the Mac, first turn on System Settings → General → Sharing → File Sharing. Sign in with your Mac name and password."
                Repeater {
                    model: backend.macs
                    delegate: QQC2.Button { required property var modelData; text: modelData.name; icon.name: "computer"; Layout.fillWidth: true; onClicked: backend.files(modelData.host) }
                }
                QQC2.Label { visible: !backend.looking && backend.macs.length === 0; text: "No Mac found yet."; opacity: .7 }
                QQC2.Button { text: backend.looking ? "Looking…" : "Look again"; enabled: !backend.looking; icon.name: "view-refresh"; onClicked: backend.look() }
            }
            Tile {
                icon_: "folder-publicshare"; key: "share"; head: "Let my Mac open files here"; body: "Shares one folder, called Shared in your home folder. The connection is encrypted and needs a password."
                RowLayout {
                    visible: backend.state.share !== true
                    Kirigami.PasswordField { id: pw; Layout.fillWidth: true; placeholderText: "Choose a password for sharing"; enabled: backend.busy === "" }
                    QQC2.Button { text: "Share"; enabled: pw.text.length >= 8 && backend.busy === ""; onClicked: { backend.share(pw.text); pw.text = "" } }
                }
                QQC2.Label { visible: backend.state.share === true; wrapMode: Text.Wrap; Layout.fillWidth: true; text: "In Finder: Go → Connect to Server → smb://" + backend.host + "   Name: " + backend.user }
            }
            Tile {
                icon_: "edit-paste"; key: "devices"; head: "Shared clipboard and quick send"; body: "Copy on one and paste on the other. Install KDE Connect on the Mac or phone, then pair them."
                QQC2.Button { visible: backend.state.devices === true; text: "Pair a device"; onClicked: backend.start("kdeconnect-app") }
            }
            Tile {
                icon_: "input-keyboard"; key: "keyboard"; head: "One keyboard and mouse"; body: "Move the pointer off the edge of one screen and onto the other. Install Deskflow on the Mac too."
                QQC2.Button { visible: backend.state.keyboard === true; text: "Set it up"; onClicked: backend.start("deskflow") }
            }
        }
    }
}
