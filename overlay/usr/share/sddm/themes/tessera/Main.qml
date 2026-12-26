import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Effects

Rectangle {
    id: root
    width: 1280; height: 800
    color: "#060912"
    readonly property real u: Math.max(.7, Math.min(width / 1280, height / 800))
    readonly property color glow: "#28e1ff"
    property int who: Math.max(0, userModel.lastIndex)
    property int session: Math.max(0, sessionModel.lastIndex)
    property bool typing: userModel.count === 0
    property string login: ""
    property string fullName: ""
    property date now: new Date()

    // Read user and session names out of SDDM's models.
    Instantiator { id: users; model: userModel; delegate: QtObject { required property string name; required property string realName } onObjectAdded: root.pick(); onObjectRemoved: root.pick() }
    Instantiator { id: sessions; model: sessionModel; delegate: QtObject { required property string name } }
    function pick() {
        const o = users.objectAt(who)
        if (o) { login = o.name; fullName = o.realName || o.name }
    }
    onWhoChanged: pick()
    function signIn() {
        const name = typing ? nameField.text : login
        if (!name) return
        note.text = ""; busy.running = true
        sddm.login(name, pass.text, session)
    }
    Connections {
        target: sddm
        function onLoginFailed() { busy.running = false; note.text = "That password didn't work. Try again."; pass.clear(); pass.forceActiveFocus(); shake.restart() }
        function onLoginSucceeded() { note.text = "" }
    }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: root.now = new Date() }
    Timer { id: busy; interval: 20000 }

    Image { id: wall; anchors.fill: parent; source: config.background; fillMode: Image.PreserveAspectCrop }

    Column {
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 70 * root.u }
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatTime(root.now, Qt.locale().timeFormat(Locale.ShortFormat).includes("AP") ? "h:mm" : "HH:mm"); color: "#f4fbff"; font { family: "Jura"; weight: Font.Light; pixelSize: 120 * root.u; letterSpacing: 4 } }
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: root.now.toLocaleDateString(Qt.locale(), "dddd, d MMMM"); color: "#d3e2f5"; font { family: "Jura"; weight: Font.Medium; pixelSize: 21 * root.u; letterSpacing: 1.5 } }
    }

    // Clear glass: the wallpaper behind the card, blurred and cut to its shape.
    ShaderEffectSource { id: behind; sourceItem: wall; sourceRect: Qt.rect(card.x, card.y, card.width, card.height); width: card.width; height: card.height; visible: false }
    Rectangle { id: shape; width: card.width; height: card.height; radius: card.radius; visible: false; layer.enabled: true }
    MultiEffect {
        x: card.x; y: card.y; width: card.width; height: card.height
        source: behind
        blurEnabled: true; blur: 1; blurMax: 56; saturation: .25; brightness: .03
        maskEnabled: true; maskSource: shape; maskThresholdMin: .5; maskSpreadAtMin: 1
        autoPaddingEnabled: false
    }
    Rectangle {
        id: card
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height * .47
        width: 380 * root.u; height: form.implicitHeight + 56 * root.u
        radius: 30 * root.u
        gradient: Gradient {
            GradientStop { position: 0; color: "#5c22304e" }
            GradientStop { position: 1; color: "#6b0a1226" }
        }
        border { width: 1; color: "#73ffffff" }
        SequentialAnimation {
            id: shake
            loops: 2
            NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: 10; duration: 50 }
            NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: -10; duration: 80 }
            NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 }
        }
        component Field: TextField {
            Layout.fillWidth: true
            implicitHeight: 46 * root.u
            leftPadding: 16 * root.u
            color: "#f4fbff"; placeholderTextColor: "#c0d0e6"
            selectionColor: root.glow; selectedTextColor: "#04121c"
            font { family: "Inter Variable"; pixelSize: 16 * root.u }
            background: Rectangle { radius: height / 2; color: "#8c0a1226"; border { width: parent.activeFocus ? 2 : 1; color: parent.activeFocus ? root.glow : "#59ffffff" } }
        }
        component Plain: Button {
            id: pb
            flat: true
            contentItem: Text { text: pb.text; color: pb.hovered || pb.activeFocus ? root.glow : "#d3e2f5"; font { family: "Inter Variable"; pixelSize: 14 * root.u; underline: pb.activeFocus } horizontalAlignment: Text.AlignHCenter }
            background: Item {}
        }
        ColumnLayout {
            id: form
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 32 * root.u }
            spacing: 14 * root.u
            RowLayout {
                visible: !root.typing
                Plain { text: "‹"; visible: users.count > 1; onClicked: root.who = (root.who + users.count - 1) % users.count; Accessible.name: "Previous user" }
                Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: root.fullName; color: "#f4fbff"; font { family: "Jura"; weight: Font.DemiBold; pixelSize: 26 * root.u } }
                Plain { text: "›"; visible: users.count > 1; onClicked: root.who = (root.who + 1) % users.count; Accessible.name: "Next user" }
            }
            Field { id: nameField; visible: root.typing; placeholderText: "User name"; onAccepted: pass.forceActiveFocus() }
            Field {
                id: pass
                placeholderText: "Password"
                echoMode: TextInput.Password
                focus: true
                onAccepted: root.signIn()
                Component.onCompleted: forceActiveFocus()
            }
            Text { id: note; Layout.fillWidth: true; visible: text !== "" || keyboard.capsLock; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; color: "#ffb08a"; font { family: "Inter Variable"; pixelSize: 14 * root.u } }
            Text { visible: keyboard.capsLock && note.text === ""; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: "Caps Lock is on"; color: "#ffcf8a"; font { family: "Inter Variable"; pixelSize: 14 * root.u } }
            Button {
                id: go
                Layout.fillWidth: true
                implicitHeight: 46 * root.u
                enabled: !busy.running
                text: busy.running ? "Signing in" : "Sign in"
                onClicked: root.signIn()
                Keys.onReturnPressed: root.signIn()
                contentItem: Text { text: go.text; color: "#04121c"; font { family: "Inter Variable"; weight: Font.DemiBold; pixelSize: 16 * root.u } horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: height / 2; color: go.hovered || go.activeFocus ? "#8ff0ff" : root.glow; opacity: go.enabled ? 1 : .6 }
            }
        }
    }
    RowLayout {
        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; bottomMargin: 22 * root.u }
        spacing: 18 * root.u
        Plain { text: root.typing ? "Choose a user" : "Other user"; visible: userModel.count > 0; onClicked: { root.typing = !root.typing; (root.typing ? nameField : pass).forceActiveFocus() } }
        Plain { visible: sessions.count > 1; text: "Desktop: " + (sessions.objectAt(root.session)?.name ?? ""); onClicked: root.session = (root.session + 1) % sessions.count }
        Plain { visible: keyboard.layouts.length > 1; text: "Keyboard: " + (keyboard.layouts[keyboard.currentLayout]?.longName ?? ""); onClicked: keyboard.currentLayout = (keyboard.currentLayout + 1) % keyboard.layouts.length }
        Plain { visible: sddm.canSuspend; text: "Sleep"; onClicked: sddm.suspend() }
        Plain { visible: sddm.canReboot; text: "Restart"; onClicked: sddm.reboot() }
        Plain { visible: sddm.canPowerOff; text: "Shut down"; onClicked: sddm.powerOff() }
    }
}
