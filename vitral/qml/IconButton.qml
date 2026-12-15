// Botão de símbolo da barra de ferramentas e da barra de título.
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: root
    required property var ui
    property string glyph: ""
    property bool active: false
    property color glyphColor: enabled ? ui.color("color.text.secondary") : ui.color("color.text.disabled")
    property string tip: ""

    implicitWidth: ui.geometry.control_height
    implicitHeight: ui.geometry.control_height
    hoverEnabled: true
    focusPolicy: Qt.NoFocus

    background: Rectangle {
        radius: root.ui.geometry.radius_small
        color: root.active ? root.ui.color("color.surface.active")
             : root.down ? root.ui.color("color.surface.active")
             : root.hovered && root.enabled ? root.ui.alpha("color.surface.active", 0.6) : "transparent"
    }
    contentItem: Item {
        Glyph {
            anchors.centerIn: parent
            path: root.ui.glyph(root.glyph)
            color: root.active || root.hovered ? root.ui.color("color.text.primary") : root.glyphColor
            size: 16
        }
    }
    ToolTip.visible: tip !== "" && hovered
    ToolTip.delay: 600
    ToolTip.text: tip
}
