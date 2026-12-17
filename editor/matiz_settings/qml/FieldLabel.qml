// Rótulo de um controle num cartão: o nome e, abaixo, uma explicação curta.
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property Ui ui
    property string text: ""
    property string hint: ""

    spacing: 2
    Text {
        visible: text !== ""
        text: root.text
        color: root.ui.color("color.text.primary")
        font.family: root.ui.typography.ui_family
        font.pointSize: root.ui.typography.ui_size_pt
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
    Text {
        visible: text !== ""
        text: root.hint
        color: root.ui.color("color.text.muted")
        font.family: root.ui.typography.ui_family
        font.pointSize: root.ui.typography.small_size_pt + 1
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
}
