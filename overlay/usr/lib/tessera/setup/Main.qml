import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Templates as T
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    title: "Tessera Setup"
    width: Kirigami.Units.gridUnit * 40
    height: Kirigami.Units.gridUnit * (backend.live ? 24 : 38)
    minimumWidth: Kirigami.Units.gridUnit * 20
    minimumHeight: Kirigami.Units.gridUnit * 18
    pageStack.initialPage: backend.live ? livePage : mainPage
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.None

    property string output: ""
    property string lastResult: ""
    property bool lastOk: true
    Connections {
        target: backend
        function onLog(t) { root.output = (root.output + t).slice(-20000) }
        function onDone(name, ok) {
            root.lastOk = ok
            root.lastResult = ok ? name + " is installed." : name + " was not installed. Check your internet connection, or open the details below."
        }
    }

    Component {
        id: livePage
        Kirigami.Page {
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width, Kirigami.Units.gridUnit * 30)
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Icon { source: "tessera"; Layout.preferredWidth: 96; Layout.preferredHeight: 96; Layout.alignment: Qt.AlignHCenter }
                Kirigami.Heading { text: "Welcome to Tessera OS"; level: 1; Layout.alignment: Qt.AlignHCenter }
                QQC2.Label {
                    Layout.fillWidth: true; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                    text: "You are running from the USB stick, and nothing on this PC has changed. Check that Wi-Fi, sound and graphics work before you install."
                }
                QQC2.Label {
                    Layout.fillWidth: true; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                    text: "Installing can erase the drive you choose. Copy anything you want to keep to another drive first."
                }
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    QQC2.Button { text: "Try it first"; onClicked: root.close() }
                    QQC2.Button { text: "Install Tessera OS"; highlighted: true; onClicked: backend.installOS() }
                }
            }
        }
    }

    Component {
        id: mainPage
        Kirigami.ScrollablePage {
            ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    Kirigami.Icon { source: "tessera"; Layout.preferredWidth: 64; Layout.preferredHeight: 64 }
                    ColumnLayout {
                        spacing: 0
                        Kirigami.Heading { text: "Set up your PC"; level: 1 }
                        QQC2.Label { text: "Add what you need. You can come back any time."; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                }
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: root.lastResult !== "" && backend.active === ""
                    type: root.lastOk ? Kirigami.MessageType.Positive : Kirigami.MessageType.Error
                    text: root.lastResult
                }
                RowLayout {
                    Kirigami.Heading { level: 3; text: "Glow"; Layout.fillWidth: true }
                    Repeater {
                        model: [["Cyan", "#28e1ff"], ["Violet", "#b07cff"], ["Ember", "#ffa046"]]
                        T.Button {
                            id: pick
                            required property var modelData
                            text: modelData[0]
                            padding: Kirigami.Units.gridUnit * .45
                            leftPadding: Kirigami.Units.gridUnit * .7; rightPadding: leftPadding
                            implicitWidth: contentItem.implicitWidth + leftPadding * 2
                            implicitHeight: contentItem.implicitHeight + padding * 2
                            background: Rectangle { radius: height / 2; color: Qt.alpha(pick.modelData[1], pick.hovered || pick.pressed ? .28 : .12); border { width: pick.visualFocus ? 2 : 1; color: Qt.alpha(pick.modelData[1], .8) } }
                            contentItem: RowLayout {
                                spacing: Kirigami.Units.gridUnit * .4
                                Rectangle { implicitWidth: Kirigami.Units.gridUnit * .7; implicitHeight: implicitWidth; radius: width / 2; color: pick.modelData[1] }
                                QQC2.Label { text: pick.text }
                            }
                            onClicked: backend.look(modelData[0].toLowerCase())
                        }
                    }
                }
                RowLayout {
                    Kirigami.Heading { level: 3; text: "Background"; Layout.fillWidth: true }
                    Repeater {
                        model: [["Glass", "#9fd8ff"], ["Horizon", "#28e1ff"], ["Solid", "#5a7ba6"]]
                        T.Button {
                            id: pickB
                            required property var modelData
                            text: modelData[0]
                            padding: Kirigami.Units.gridUnit * .45
                            leftPadding: Kirigami.Units.gridUnit * .7; rightPadding: leftPadding
                            implicitWidth: contentItem.implicitWidth + leftPadding * 2
                            implicitHeight: contentItem.implicitHeight + padding * 2
                            background: Rectangle { radius: height / 2; color: Qt.alpha(pickB.modelData[1], pickB.hovered || pickB.pressed ? .28 : .12); border { width: pickB.visualFocus ? 2 : 1; color: Qt.alpha(pickB.modelData[1], .8) } }
                            contentItem: RowLayout {
                                spacing: Kirigami.Units.gridUnit * .4
                                Rectangle { implicitWidth: Kirigami.Units.gridUnit * .7; implicitHeight: implicitWidth; radius: width / 2; color: pickB.modelData[1] }
                                QQC2.Label { text: pickB.text }
                            }
                            onClicked: backend.background(modelData[0].toLowerCase())
                        }
                    }
                }
                Kirigami.Separator { Layout.fillWidth: true }
                RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 0
                        Kirigami.Heading { level: 3; text: "Tessera AI" }
                        QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Download a model that runs on this PC. Open it later with Meta+Space, or type ai in a terminal." }
                    }
                    QQC2.Button { text: "Choose a model"; onClicked: backend.openAI() }
                }
                Kirigami.Separator { Layout.fillWidth: true }
                RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 0
                        Kirigami.Heading { level: 3; text: "Backup" }
                        QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Keep safe copies of your files on another drive, every hour." }
                    }
                    QQC2.Button { text: "Set up"; onClicked: backend.openBackup() }
                }
                Repeater {
                    model: backend.tools
                    ColumnLayout {
                        id: item
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Separator { Layout.fillWidth: true }
                        RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 0
                                Kirigami.Heading { level: 3; text: item.modelData.name }
                                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: item.modelData.note }
                            }
                            QQC2.BusyIndicator { visible: backend.active === item.modelData.id; running: visible }
                            QQC2.Button {
                                enabled: !item.modelData.installed && backend.active === ""
                                text: item.modelData.installed ? "Installed" : backend.active === item.modelData.id ? "Installing" : "Install"
                                onClicked: { root.output = ""; root.lastResult = ""; backend.install(item.modelData.id) }
                            }
                        }
                    }
                }
                QQC2.CheckBox { id: details; text: "Show details"; visible: root.output !== "" }
                QQC2.TextArea {
                    visible: details.visible && details.checked
                    Layout.fillWidth: true
                    readOnly: true; font.family: "monospace"; wrapMode: TextEdit.WrapAnywhere
                    text: root.output
                }
            }
        }
    }
}
