import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    title: "Backup"
    width: Kirigami.Units.gridUnit * 32; height: Kirigami.Units.gridUnit * 31
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.None
    Connections { target: backend; function onSaid(t) { note.text = t; note.visible = true } }

    pageStack.initialPage: Kirigami.ScrollablePage {
        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing
            RowLayout {
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Icon { source: "tessera-backup"; implicitWidth: 64; implicitHeight: 64 }
                ColumnLayout {
                    spacing: 0; Layout.fillWidth: true
                    Kirigami.Heading { level: 1; text: backend.ready ? backend.status : "Keep your files safe"; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    QQC2.Label {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; opacity: .78
                        text: !backend.ready ? "If this PC breaks, a copy on another drive is how you get everything back." : backend.plugged ? "On " + backend.drive + ". Runs every hour while it's plugged in." : "Plug in " + backend.drive + " to back up."
                    }
                }
            }
            Kirigami.InlineMessage { id: note; Layout.fillWidth: true; showCloseButton: true; type: Kirigami.MessageType.Information }
            Kirigami.InlineMessage { Layout.fillWidth: true; visible: backend.ready && backend.busy === "" && backend.trouble !== "" && backend.plugged; type: Kirigami.MessageType.Warning; text: backend.trouble }

            // --- first time
            ColumnLayout {
                visible: !backend.ready; spacing: Kirigami.Units.largeSpacing; Layout.fillWidth: true
                Kirigami.Heading { level: 3; text: "1. Choose a drive" }
                QQC2.ComboBox {
                    id: pick; Layout.fillWidth: true; visible: backend.drives.length > 0; model: backend.drives; textRole: "text"; valueRole: "uuid"; enabled: backend.busy === ""
                    onCurrentValueChanged: old.model = [""].concat(backend.others(currentValue ?? ""))
                }
                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: backend.drives.length > 0 ? "Nothing on the drive is erased. The copies go in their own folder." : "Plug in a USB drive or external disk. It shows up here by itself." }
                RowLayout {
                    visible: old.count > 1; Layout.fillWidth: true
                    QQC2.Label { text: "Use the backup of:" }
                    QQC2.ComboBox { id: old; Layout.fillWidth: true; displayText: currentText || "This PC (new)"; delegate: QQC2.ItemDelegate { required property string modelData; width: old.width; text: modelData || "This PC (new)" } }
                }
                Kirigami.Heading { level: 3; text: "2. Choose a backup password" }
                Kirigami.PasswordField { id: a; Layout.fillWidth: true; placeholderText: "At least 8 characters"; enabled: backend.busy === "" }
                Kirigami.PasswordField { id: b; Layout.fillWidth: true; placeholderText: "Type it again"; enabled: backend.busy === "" }
                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; font.weight: Font.DemiBold; text: "Write this password down and keep it away from this PC. Without it, nobody can open the backup, not even you." }
                QQC2.Button {
                    highlighted: true; text: backend.busy === "setup" ? "Getting the drive ready…" : "Start backing up"
                    enabled: backend.busy === "" && backend.drives.length > 0 && a.text.length >= 8 && a.text === b.text
                    onClicked: { backend.setUp(pick.currentValue, a.text, old.currentText); a.text = b.text = "" }
                }
            }
            // --- every day
            QQC2.ProgressBar { Layout.fillWidth: true; visible: backend.busy === "backup" || backend.busy === "restore"; from: 0; to: 1; value: backend.done; indeterminate: backend.done <= 0 }
            ColumnLayout {
                visible: backend.ready; spacing: Kirigami.Units.largeSpacing; Layout.fillWidth: true
                QQC2.Button { highlighted: true; text: backend.busy === "backup" ? "Backing up…" : "Back up now"; icon.name: "backup"; enabled: backend.busy === "" && backend.plugged; onClicked: backend.now() }
                Kirigami.Separator { Layout.fillWidth: true }
                Kirigami.Heading { level: 3; text: "Get files back" }
                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Look through your copies by date and copy out what you need. Or bring everything back: it goes in a new folder, so nothing you have now is replaced." }
                RowLayout {
                    QQC2.Button { text: backend.busy === "browse" ? "Opening…" : "Look through copies"; icon.name: "view-history"; enabled: backend.busy === "" && backend.plugged; onClicked: backend.browse() }
                    QQC2.Button { text: backend.busy === "restore" ? "Bringing back…" : "Bring everything back"; icon.name: "edit-undo"; enabled: backend.busy === "" && backend.plugged; onClicked: backend.restore() }
                }
                Kirigami.Separator { Layout.fillWidth: true }
                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; opacity: .78; text: "Includes your files and settings. Leaves out apps, games and downloaded AI models, which you can install again. Unplug the drive when no backup is running." }
                QQC2.Button { flat: true; text: "Use a different drive"; enabled: backend.busy === ""; onClicked: backend.change() }
            }
        }
    }
}
