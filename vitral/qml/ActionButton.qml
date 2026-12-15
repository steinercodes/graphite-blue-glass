// Botão com texto: neutro, de destaque (accent) ou destrutivo.
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button
    required property var ui
    property string role: "neutral" // neutral | accent | destructive
    readonly property color fill: role === "accent" ? ui.color("color.accent.base")
                                : role === "destructive" ? ui.color("color.state.negative")
                                : ui.color("color.surface.button")

    implicitHeight: ui.geometry.control_height
    implicitWidth: Math.max(88, label.implicitWidth + 24)
    hoverEnabled: true

    background: Rectangle {
        radius: button.ui.geometry.radius_small
        color: button.fill
        opacity: !button.enabled ? 0.45 : button.down ? 0.8 : button.hovered ? 0.92 : 1
        border.width: button.ui.geometry.border_width
        border.color: button.ui.color("color.border.strong")
    }
    contentItem: Text {
        id: label
        text: button.text
        opacity: button.enabled ? 1 : 0.6
        color: button.role === "neutral" ? button.ui.color("color.text.primary") : button.ui.color("color.text.on_accent")
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        font.family: button.ui.typography.ui_family
        font.pointSize: button.ui.typography.ui_size_pt
    }
}
