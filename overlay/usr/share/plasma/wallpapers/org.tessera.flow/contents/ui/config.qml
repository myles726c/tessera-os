import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
Kirigami.FormLayout {
    property string cfg_Glow
    property string cfg_Scene
    property alias cfg_Always: always.checked
    property alias cfg_Animate: move.checked
    QQC2.ComboBox {
        Kirigami.FormData.label: "Background:"
        model: [{ t: "Glass", v: "glass" }, { t: "Horizon", v: "horizon" }, { t: "Solid colour", v: "solid" }]
        textRole: "t"; valueRole: "v"
        onActivated: cfg_Scene = currentValue
        Component.onCompleted: currentIndex = Math.max(0, indexOfValue(cfg_Scene))
    }
    QQC2.ComboBox {
        Kirigami.FormData.label: "Glow:"
        model: [{ t: "Cyan", v: "cyan" }, { t: "Violet", v: "violet" }, { t: "Ember", v: "ember" }]
        textRole: "t"; valueRole: "v"
        onActivated: cfg_Glow = currentValue
        Component.onCompleted: currentIndex = Math.max(0, indexOfValue(cfg_Glow))
    }
    QQC2.CheckBox { id: move; text: "Animate when the desktop is visible" }
    QQC2.CheckBox { id: always; text: "Keep moving (used by the screensaver)" }
}
