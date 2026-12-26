import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    title: "Tessera AI"
    width: Kirigami.Units.gridUnit * 42
    height: Kirigami.Units.gridUnit * 38
    minimumWidth: Kirigami.Units.gridUnit * 20
    minimumHeight: Kirigami.Units.gridUnit * 20

    pageStack.initialPage: backend.current === "" ? modelsPage : chatPage
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.ToolBar
    pageStack.columnView.columnResizeMode: Kirigami.ColumnView.SingleColumn

    ListModel { id: talk }

    function submit(text) {
        if (backend.busy || !text.trim()) return false
        talk.append({ who: "you", body: text, failed: false })
        talk.append({ who: "ai", body: "", failed: false })
        backend.send(text)
        return true
    }

    Connections {
        target: backend
        function onPiece(t) {
            const i = talk.count - 1
            talk.setProperty(i, "body", talk.get(i).body + t)
        }
        function onFinished(err) {
            const i = talk.count - 1
            if (err) {
                talk.setProperty(i, "failed", true)
                talk.setProperty(i, "body", (talk.get(i).body ? talk.get(i).body + "\n\n" : "") + err)
            } else if (talk.get(i).body === "") {
                talk.setProperty(i, "body", "Stopped.")
            }
        }
        function onPullFailed(err) { root.showPassiveNotification(err, "long") }
    }

    Component {
        id: chatPage
        Kirigami.ScrollablePage {
            title: backend.current
            actions: [
                Kirigami.Action {
                    text: "New chat"; icon.name: "document-new"
                    enabled: talk.count > 0 && !backend.busy
                    shortcut: "Ctrl+N"
                    onTriggered: { talk.clear(); backend.clear() }
                },
                Kirigami.Action {
                    text: "Models"; icon.name: "configure"
                    onTriggered: root.pageStack.replace(modelsPage)
                }
            ]
            ListView {
                id: list
                model: talk
                spacing: Kirigami.Units.largeSpacing
                topMargin: Kirigami.Units.largeSpacing
                bottomMargin: Kirigami.Units.largeSpacing
                property bool follow: true
                onMovementEnded: follow = atYEnd
                onContentHeightChanged: if (follow) Qt.callLater(positionViewAtEnd)
                onCountChanged: { follow = true; Qt.callLater(positionViewAtEnd) }

                Orb { anchors { horizontalCenter: parent.horizontalCenter; bottom: hello.top; bottomMargin: Kirigami.Units.gridUnit } visible: talk.count === 0; width: Kirigami.Units.gridUnit * 8 }
                Kirigami.PlaceholderMessage {
                    id: hello
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: Kirigami.Units.gridUnit * 4
                    width: parent.width - Kirigami.Units.gridUnit * 4
                    visible: talk.count === 0
                    text: "What are you working on?"
                    explanation: "This AI runs on your PC, so your code and questions stay here. It can make mistakes, so check anything important."
                }

                delegate: Item {
                    id: row
                    required property string who
                    required property string body
                    required property bool failed
                    readonly property bool mine: who === "you"
                    width: ListView.view.width
                    height: bubble.height
                    Kirigami.ShadowedRectangle {
                        id: bubble
                        readonly property real pad: Kirigami.Units.largeSpacing
                        readonly property real most: row.width - Kirigami.Units.gridUnit * (row.mine ? 6 : 2)
                        x: row.mine ? row.width - width - pad : pad
                        width: row.mine ? Math.min(most, words.implicitWidth + pad * 2) : row.width - pad * 2
                        height: (row.body === "" ? Kirigami.Units.iconSizes.medium : words.height) + pad * 2 + (copy.visible ? copy.height : 0)
                        radius: 14
                        border { width: row.mine ? 0 : 1; color: Qt.alpha(Kirigami.Theme.focusColor, .35) }
                        color: row.failed ? Kirigami.Theme.negativeBackgroundColor
                             : row.mine ? Kirigami.Theme.highlightColor : Kirigami.Theme.alternateBackgroundColor
                        Orb {
                            visible: row.body === ""; busy: true
                            x: bubble.pad; anchors.verticalCenter: parent.verticalCenter
                            width: Kirigami.Units.iconSizes.medium
                        }
                        Kirigami.SelectableLabel {
                            id: words
                            x: bubble.pad; y: bubble.pad
                            width: row.mine ? Math.min(implicitWidth, bubble.most - bubble.pad * 2) : bubble.width - bubble.pad * 2
                            text: row.body
                            textFormat: row.mine || row.failed ? TextEdit.PlainText : TextEdit.MarkdownText
                            wrapMode: TextEdit.Wrap
                            color: row.mine && !row.failed ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
                            onLinkActivated: link => { if (/^https?:/.test(link)) Qt.openUrlExternally(link) }
                        }
                        QQC2.ToolButton {
                            id: copy
                            visible: !row.mine && !row.failed && row.body !== "" && !backend.busy
                            anchors { bottom: parent.bottom; right: parent.right; margins: Kirigami.Units.smallSpacing }
                            icon.name: "edit-copy"; text: "Copy"
                            onClicked: backend.copy(row.body)
                        }
                    }
                }
            }
            footer: QQC2.ToolBar {
                contentItem: RowLayout {
                    QQC2.ScrollView {
                        Layout.fillWidth: true
                        Layout.maximumHeight: Kirigami.Units.gridUnit * 8
                        QQC2.TextArea {
                            id: input
                            placeholderText: "Ask anything. Shift+Enter starts a new line."
                            wrapMode: TextEdit.Wrap
                            focus: true
                            Component.onCompleted: forceActiveFocus()
                            Keys.onPressed: e => {
                                if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !(e.modifiers & Qt.ShiftModifier)) {
                                    e.accepted = true
                                    if (root.submit(text)) clear()
                                }
                            }
                        }
                    }
                    QQC2.Button {
                        visible: !backend.busy
                        text: "Send"; icon.name: "document-send"
                        enabled: input.text.trim() !== ""
                        onClicked: if (root.submit(input.text)) input.clear()
                    }
                    QQC2.Button {
                        visible: backend.busy
                        text: "Stop"; icon.name: "media-playback-stop"
                        onClicked: backend.stop()
                    }
                }
            }
        }
    }

    Component {
        id: modelsPage
        Kirigami.ScrollablePage {
            title: "AI models"
            actions: Kirigami.Action {
                text: "Back to chat"; icon.name: "go-previous"
                enabled: backend.current !== ""
                onTriggered: root.pageStack.replace(chatPage)
            }
            ColumnLayout {
                spacing: Kirigami.Units.largeSpacing
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: "Pick a model to download. You need the internet once; after that it works offline. Bigger models answer better but are slower and use more memory."
                }
                Repeater {
                    model: backend.models
                    Kirigami.AbstractCard {
                        id: card
                        required property var modelData
                        readonly property bool active: backend.pulling === modelData.id
                        Layout.fillWidth: true
                        contentItem: ColumnLayout {
                            RowLayout {
                                Layout.fillWidth: true
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 0
                                    Kirigami.Heading { level: 3; text: card.modelData.name + (card.modelData.recommended ? "  (best fit for this PC)" : ""); Layout.fillWidth: true; wrapMode: Text.Wrap }
                                    QQC2.Label {
                                        Layout.fillWidth: true; wrapMode: Text.Wrap
                                        text: card.modelData.note + (card.modelData.size_gb > 0 ? "  " + card.modelData.size_gb + " GB download." : "")
                                    }
                                }
                                QQC2.Button {
                                    visible: !card.active
                                    enabled: !card.modelData.current && (card.modelData.installed || backend.pulling === "")
                                    text: card.modelData.current ? "In use" : card.modelData.installed ? "Use" : "Download"
                                    highlighted: card.modelData.recommended && !card.modelData.installed
                                    onClicked: card.modelData.installed ? backend.use(card.modelData.id) : backend.pull(card.modelData.id)
                                }
                                QQC2.Button { visible: card.active; text: "Pause"; onClicked: backend.cancelPull() }
                            }
                            QQC2.ProgressBar {
                                id: bar
                                visible: card.active
                                Layout.fillWidth: true
                                indeterminate: value === 0
                                Connections {
                                    target: backend
                                    function onProgress(mid, f) { if (mid === card.modelData.id) bar.value = f }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
