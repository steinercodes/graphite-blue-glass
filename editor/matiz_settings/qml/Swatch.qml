// Uma cor de destaque para escolher: o círculo da cor, com um anel quando escolhida.
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: root
    required property Ui ui
    required property color swatch
    property bool selected: false

    implicitWidth: 34
    implicitHeight: 34
    hoverEnabled: true
    Accessible.role: Accessible.RadioButton
    Accessible.checked: selected
    Accessible.name: text

    background: Rectangle {
        radius: width / 2
        color: "transparent"
        border.width: root.selected || root.visualFocus ? 2 : (root.hovered ? 1 : 0)
        border.color: root.visualFocus ? root.ui.color("color.state.focus") : root.ui.color("color.text.primary")
    }
    contentItem: Item {
        Rectangle {
            anchors.centerIn: parent
            width: 24
            height: 24
            radius: 12
            color: root.swatch
        }
    }
    ToolTip.visible: hovered && text !== ""
    ToolTip.delay: 500
    ToolTip.text: text
}
