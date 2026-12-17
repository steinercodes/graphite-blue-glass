// Linha da barra lateral: símbolo e nome; a selecionada tem o fundo do item ativo.
import QtQuick
import QtQuick.Controls
import "quicksettings" as Quick

AbstractButton {
    id: root
    required property Ui ui
    property string glyph: ""
    // Um símbolo das configurações rápidas da barra (o Glyph do widget), nas páginas de sistema.
    property string quickGlyph: ""
    property bool selected: false

    implicitHeight: ui.geometry.control_height + 10
    hoverEnabled: true
    Accessible.role: Accessible.PageTab
    Accessible.name: text
    Accessible.selected: selected

    background: Rectangle {
        radius: root.ui.geometry.radius_medium
        color: root.selected ? root.ui.color("color.surface.active")
             : root.hovered ? root.ui.alpha("color.surface.active", 0.5) : "transparent"
        border.width: root.visualFocus ? 2 : 0
        border.color: root.ui.color("color.state.focus")
    }
    contentItem: Item {
        Row {
            anchors.left: parent.left
            anchors.leftMargin: root.ui.geometry.spacing_unit * 3
            anchors.verticalCenter: parent.verticalCenter
            spacing: root.ui.geometry.spacing_unit * 3
            Glyph {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.quickGlyph === ""
                path: root.ui.glyph(root.glyph)
                color: root.selected ? root.ui.color("color.accent.base") : root.ui.color("color.text.secondary")
                size: 16
            }
            Quick.Glyph {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.quickGlyph !== ""
                name: root.quickGlyph
                color: root.selected ? root.ui.color("color.accent.base") : root.ui.color("color.text.secondary")
                lineWidth: 1.6
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: root.text
                color: root.selected ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                font.weight: root.selected ? root.ui.typography.title_weight : Font.Normal
                elide: Text.ElideRight
                width: root.width - 3 * root.ui.geometry.spacing_unit * 3 - 16
            }
        }
    }
}
