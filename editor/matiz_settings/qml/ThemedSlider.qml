// Controle deslizante no tema: trilho, parte preenchida no acento e o puxador.
import QtQuick
import QtQuick.Controls

Slider {
    id: root
    required property Ui ui

    implicitHeight: 28
    background: Rectangle {
        x: root.leftPadding
        y: root.topPadding + root.availableHeight / 2 - height / 2
        width: root.availableWidth
        height: 6
        radius: 3
        color: root.ui.color("color.surface.input")
        border.width: root.ui.geometry.border_width
        border.color: root.ui.color("color.border.subtle")
        Rectangle {
            width: root.visualPosition * parent.width
            height: parent.height
            radius: 3
            color: root.enabled ? root.ui.color("color.accent.base") : root.ui.color("color.text.disabled")
        }
    }
    handle: Rectangle {
        x: root.leftPadding + root.visualPosition * (root.availableWidth - width)
        y: root.topPadding + root.availableHeight / 2 - height / 2
        width: 18
        height: 18
        radius: 9
        color: root.ui.color("color.text.primary")
        border.width: root.visualFocus ? 3 : 0
        border.color: root.ui.color("color.state.focus")
    }
}
