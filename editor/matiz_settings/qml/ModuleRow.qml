// Um módulo do KDE numa lista: nome e descrição; os que abrem na janela do KDE têm a seta de fora.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: root
    required property Ui ui
    required property var module

    implicitHeight: content.implicitHeight + 2 * ui.geometry.spacing_unit * 3
    hoverEnabled: true
    Accessible.role: Accessible.Button
    Accessible.name: module.name
    Accessible.description: module.description

    background: Rectangle {
        radius: root.ui.geometry.radius_medium
        color: root.down ? root.ui.color("color.surface.active")
             : root.hovered ? root.ui.alpha("color.surface.active", 0.55) : "transparent"
        border.width: root.visualFocus ? 2 : 0
        border.color: root.ui.color("color.state.focus")
    }
    contentItem: RowLayout {
        id: content
        spacing: root.ui.geometry.spacing_unit * 3
        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true
            Layout.leftMargin: root.ui.geometry.spacing_unit * 3
            Text {
                text: root.module.name
                color: root.ui.color("color.text.primary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Text {
                visible: text !== ""
                text: root.module.description
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt + 1
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
        Glyph {
            path: root.ui.glyph(root.module.kind === "widgets" ? "external" : "chevron")
            color: root.ui.color("color.text.muted")
            size: 14
            Layout.rightMargin: root.ui.geometry.spacing_unit * 3
        }
    }
}
