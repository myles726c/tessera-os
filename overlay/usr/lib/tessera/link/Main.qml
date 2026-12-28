import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import QtQuick.Dialogs
import org.kde.kirigami as Kirigami
import org.kde.prison as Prison

Kirigami.ApplicationWindow {
    id: root
    title: "Link"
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

    FileDialog { id: pick; title: "Choose files for the phone"; fileMode: FileDialog.OpenFiles; onAccepted: backend.phoneOffer(selectedFiles) }

    pageStack.initialPage: Kirigami.ScrollablePage {
        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Heading { text: "Your phone, your Mac and this PC"; level: 1; wrapMode: Text.Wrap; Layout.fillWidth: true }
            QQC2.Label { text: "They need to be on the same Wi-Fi, and not on a guest network. Everything here is off until you turn it on, and only works on your home network."; wrapMode: Text.Wrap; opacity: .78; Layout.fillWidth: true; Layout.bottomMargin: 6 }
            Tile {
                icon_: "smartphone"; head: "Connect my phone"; body: "Works with any iPhone or Android. Scan a code to send photos, files and text both ways. No app needed."
                QQC2.Button {
                    visible: backend.phoneLink === ""; enabled: backend.busy === ""; highlighted: true; icon.name: "view-barcode-qr"
                    text: backend.busy === "phone" ? "Getting ready…" : "Show the code"; onClicked: backend.phoneStart()
                }
                RowLayout {
                    visible: backend.phoneLink !== ""; spacing: Kirigami.Units.gridUnit
                    Rectangle {
                        Layout.preferredWidth: 212; Layout.preferredHeight: 212; Layout.alignment: Qt.AlignTop; radius: 18; color: "white"
                        Prison.Barcode { anchors { fill: parent; margins: 14 } barcodeType: Prison.Barcode.QRCode; content: backend.phoneLink; Accessible.name: "Code to scan with your phone" }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: Kirigami.Units.smallSpacing
                        QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Point your phone's camera at the code and tap the link. The code stops working when you close this." }
                        QQC2.Button { text: "Send files to the phone"; icon.name: "document-send"; onClicked: pick.open() }
                        QQC2.TextField { Layout.fillWidth: true; placeholderText: "Text or link for the phone"; onTextEdited: backend.phoneText(text) }
                        QQC2.Label { visible: backend.phoneOffers.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; opacity: .78; text: "Ready on the phone: " + backend.phoneOffers.join(", ") }
                        QQC2.Button { text: "Stop"; icon.name: "network-disconnect"; onClicked: backend.phoneStop() }
                    }
                }
                RowLayout {
                    visible: backend.phoneGot.length > 0
                    QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText; font.weight: Font.DemiBold; text: "Received: " + backend.phoneGot.join(", ") }
                    QQC2.Button { text: "Open folder"; icon.name: "folder-open"; onClicked: backend.phoneFolder() }
                }
                RowLayout {
                    visible: backend.phoneNote.length > 0
                    QQC2.Label { Layout.fillWidth: true; elide: Text.ElideRight; maximumLineCount: 3; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: "Text from phone: " + backend.phoneNote }
                    QQC2.Button { text: "Copy"; icon.name: "edit-copy"; onClicked: backend.phoneCopy() }
                }
            }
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
                icon_: "edit-paste"; key: "devices"; head: "Shared clipboard and quick send"; body: "Install KDE Connect on the Mac or phone, then pair them. Best on Android, where it also shows calls and notifications. On iPhone it only works while its app is open."
                QQC2.Button { visible: backend.state.devices === true; text: "Pair a device"; onClicked: backend.start("kdeconnect-app") }
            }
            Tile {
                icon_: "input-keyboard"; key: "keyboard"; head: "One keyboard and mouse"; body: "Move the pointer off the edge of one screen and onto the other. Install Deskflow on the Mac too."
                QQC2.Button { visible: backend.state.keyboard === true; text: "Set it up"; onClicked: backend.start("deskflow") }
            }
        }
    }
}
