// Título e descrição de uma página, com o botão de voltar quando há para onde voltar.
import QtQuick
import QtQuick.Layouts

RowLayout {
    id: root
    required property Ui ui
    property string title: ""
    property string description: ""
    property bool canGoBack: false
    signal back()

    spacing: ui.geometry.spacing_unit * 3

    IconButton {
        ui: root.ui
        visible: root.canGoBack
        glyph: "back"
        tip: i18n.t("Voltar")
        Layout.alignment: Qt.AlignTop
        onClicked: root.back()
    }
    ColumnLayout {
        spacing: root.ui.geometry.spacing_unit
        Layout.fillWidth: true
        Text {
            text: root.title
            color: root.ui.color("color.text.primary")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt + 6
            font.weight: Font.DemiBold
            elide: Text.ElideRight
            Layout.fillWidth: true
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
}
