// Cartão de uma página do Matiz: título opcional e o conteúdo empilhado.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    required property Ui ui
    property string title: ""
    property string description: ""
    default property alias content: body.data

    implicitHeight: column.implicitHeight + 2 * ui.geometry.card_padding
    radius: ui.geometry.radius_large
    color: ui.surface("color.surface.card", "view")
    border.width: ui.geometry.border_width
    border.color: ui.color("color.border.subtle")

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: root.ui.geometry.card_padding
        spacing: root.ui.geometry.spacing_unit * 3

        ColumnLayout {
            visible: root.title !== ""
            spacing: 2
            Layout.fillWidth: true
            Text {
                text: root.title
                color: root.ui.color("color.text.primary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt + 1
                font.weight: Font.DemiBold
            }
            Text {
                visible: text !== ""
                text: root.description
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        ColumnLayout {
            id: body
            spacing: root.ui.geometry.spacing_unit * 3
            Layout.fillWidth: true
        }
    }
}
