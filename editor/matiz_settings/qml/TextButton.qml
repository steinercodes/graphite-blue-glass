// Botão com texto do rodapé (Padrões, Restaurar, Aplicar). `primary` é o da ação principal.
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: root
    required property Ui ui
    property string glyph: ""
    property bool primary: false

    implicitHeight: ui.geometry.control_height + 4
    implicitWidth: row.implicitWidth + 2 * ui.geometry.card_padding
    hoverEnabled: true
    Accessible.name: text

    background: Rectangle {
        radius: root.ui.geometry.radius_medium
        opacity: root.enabled ? 1 : 0.45
        color: root.primary ? (root.hovered ? root.ui.color("color.accent.hover") : root.ui.color("color.accent.base"))
             : root.down ? root.ui.color("color.surface.active")
             : root.hovered ? root.ui.color("color.surface.button_alt") : root.ui.color("color.surface.button")
        border.width: root.visualFocus ? 2 : root.ui.geometry.border_width
        border.color: root.visualFocus ? root.ui.color("color.state.focus")
                    : root.primary ? "transparent" : root.ui.color("color.border.subtle")
    }
    contentItem: Item {
        opacity: root.enabled ? 1 : 0.45
        Row {
            id: row
            anchors.centerIn: parent
            spacing: root.ui.geometry.spacing_unit * 2
            Glyph {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.glyph !== ""
                path: root.ui.glyph(root.glyph)
                color: label.color
                size: 14
            }
            Text {
                id: label
                anchors.verticalCenter: parent.verticalCenter
                text: root.text
                color: root.primary ? root.ui.color("color.text.on_accent") : root.ui.color("color.text.primary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
            }
        }
    }
}
