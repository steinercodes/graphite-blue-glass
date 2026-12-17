// Escolha entre poucas opções (posição do dock, visibilidade): uma fila de botões, o escolhido no acento.
import QtQuick

Flow {
    id: root
    required property Ui ui
    // [{ value, text }]
    property var options: []
    property string value: ""
    signal chosen(string value)

    spacing: ui.geometry.spacing_unit * 2
    Repeater {
        model: root.options
        delegate: TextButton {
            required property var modelData
            ui: root.ui
            primary: root.value === modelData.value
            text: modelData.text
            Accessible.role: Accessible.RadioButton
            Accessible.checked: primary
            onClicked: if (!primary) root.chosen(modelData.value)
        }
    }
}
