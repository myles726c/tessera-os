import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
Kirigami.FormLayout {
    property string cfg_Glow
    property alias cfg_Animate: move.checked
    QQC2.ComboBox {
        Kirigami.FormData.label: "Glow:"
        model: [{ t: "Cyan", v: "cyan" }, { t: "Violet", v: "violet" }, { t: "Ember", v: "ember" }]
        textRole: "t"; valueRole: "v"
        onActivated: cfg_Glow = currentValue
        Component.onCompleted: currentIndex = Math.max(0, indexOfValue(cfg_Glow))
    }
    QQC2.CheckBox { id: move; text: "Animate when the desktop is visible" }
}
