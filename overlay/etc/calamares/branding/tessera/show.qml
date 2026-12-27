import QtQuick
import calamares.slideshow 1.0

Presentation {
    id: show
    function onActivate() {}
    function onLeave() {}
    Timer { interval: 12000; running: true; repeat: true; onTriggered: show.goToNextSlide() }
    // Slides only cover part of the page, so the background belongs to the whole show.
    Rectangle {
        anchors.fill: parent; z: -1; color: "#060912"
        Image { anchors.fill: parent; source: "file:///usr/share/wallpapers/Tessera/contents/glass/cyan.jpg"; fillMode: Image.PreserveAspectCrop; opacity: 0.55 }
    }
    component Tip: Slide {
        property string head
        property string body
        Column {
            anchors.centerIn: parent
            width: parent.width * 0.7
            spacing: 14
            Text { width: parent.width; text: head; color: "#ffffff"; font.pixelSize: 28; font.bold: true; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
            Text { width: parent.width; text: body; color: "#c5d0d8"; font.pixelSize: 16; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
        }
    }
    Tip { head: "AI that stays on your PC"; body: "Press Meta+Space to ask a question. After you download a model, it works offline and your code is not sent anywhere." }
    Tip { head: "Help in the terminal"; body: "Try: ai do find the ten largest files here. You see the command first and decide whether to run it." }
    Tip { head: "Ready to build"; body: "Python, Node.js, C and C++, Git and Podman are included. Tessera Setup adds VS Code, Rust, Go, Docker and more." }
}
