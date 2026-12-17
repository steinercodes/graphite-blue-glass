// Interruptor no tema, com o texto à esquerda.
import QtQuick
import QtQuick.Controls

Switch {
    id: root
    required property Ui ui

    hoverEnabled: true
    indicator: Rectangle {
        x: root.width - width - root.rightPadding
        y: root.topPadding + root.availableHeight / 2 - height / 2
        implicitWidth: 40
        implicitHeight: 22
        radius: 11
        color: root.checked ? root.ui.color("color.accent.base") : root.ui.color("color.surface.input")
        border.width: root.visualFocus ? 2 : root.ui.geometry.border_width
        border.color: root.visualFocus ? root.ui.color("color.state.focus") : root.ui.color("color.border.subtle")
        Rectangle {
            x: root.checked ? parent.width - width - 3 : 3
            anchors.verticalCenter: parent.verticalCenter
            width: 16
            height: 16
            radius: 8
            color: root.checked ? root.ui.color("color.text.on_accent") : root.ui.color("color.text.secondary")
            Behavior on x { NumberAnimation { duration: 120 } }
        }
    }
    contentItem: Text {
        rightPadding: root.indicator.width + 12
        text: root.text
        color: root.ui.color("color.text.primary")
        font.family: root.ui.typography.ui_family
        font.pointSize: root.ui.typography.ui_size_pt
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.WordWrap
    }
}
