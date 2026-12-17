// Uma linha de lista das páginas de sistema (saída de som, rede, aparelho Bluetooth): símbolo,
// nome, detalhe e a marca de escolhido; clicar ativa.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "quicksettings" as Quick

AbstractButton {
    id: root
    required property Ui ui
    property string glyph: ""
    property string detail: ""

    implicitHeight: Math.max(ui.geometry.control_height + 12, column.implicitHeight + 12)
    hoverEnabled: true
    // A marca vem do sistema (`checked`), não do clique.
    checkable: false
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.description: detail
    Accessible.checked: checked

    background: Rectangle {
        radius: root.ui.geometry.radius_medium
        color: root.down ? root.ui.color("color.surface.active")
             : root.checked ? root.ui.alpha("color.accent.base", 0.14)
             : root.hovered ? root.ui.alpha("color.surface.active", 0.55) : "transparent"
        border.width: root.visualFocus ? 2 : 0
        border.color: root.ui.color("color.state.focus")
    }
    contentItem: RowLayout {
        spacing: root.ui.geometry.spacing_unit * 3
        Quick.Glyph {
            visible: root.glyph !== ""
            name: root.glyph
            color: root.checked ? root.ui.color("color.accent.base") : root.ui.color("color.text.secondary")
            lineWidth: 1.6
            Layout.leftMargin: root.ui.geometry.spacing_unit * 3
        }
        ColumnLayout {
            id: column
            spacing: 1
            Layout.fillWidth: true
            Layout.leftMargin: root.glyph === "" ? root.ui.geometry.spacing_unit * 3 : 0
            Text {
                text: root.text
                color: root.ui.color("color.text.primary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Text {
                visible: text !== ""
                text: root.detail
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt + 1
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
        Glyph {
            visible: root.checked
            path: root.ui.glyph("check")
            color: root.ui.color("color.accent.base")
            size: 16
            Layout.rightMargin: root.ui.geometry.spacing_unit * 3
        }
    }
}
