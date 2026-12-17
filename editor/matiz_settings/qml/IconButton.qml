// Botão de símbolo (barra de título, voltar).
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: root
    required property Ui ui
    property string glyph: ""
    property string tip: ""

    implicitWidth: ui.geometry.control_height
    implicitHeight: ui.geometry.control_height
    hoverEnabled: true
    Accessible.name: tip

    background: Rectangle {
        radius: root.ui.geometry.radius_small
        color: root.down || root.visualFocus ? root.ui.color("color.surface.active")
             : root.hovered ? root.ui.alpha("color.surface.active", 0.6) : "transparent"
    }
    contentItem: Item {
        Glyph {
            anchors.centerIn: parent
            path: root.ui.glyph(root.glyph)
            color: root.hovered ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
            size: 16
        }
    }
    ToolTip.visible: tip !== "" && hovered
    ToolTip.delay: 600
    ToolTip.text: tip
}
