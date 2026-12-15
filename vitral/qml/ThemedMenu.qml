// Menu de contexto com as cores e raios do tema.
import QtQuick
import QtQuick.Controls

Menu {
    id: menu
    required property var ui

    padding: ui.geometry.spacing_unit
    background: Rectangle {
        implicitWidth: 220
        radius: menu.ui.geometry.radius_large
        color: menu.ui.color("color.surface.card_raised")
        border.width: menu.ui.geometry.border_width
        border.color: menu.ui.color("color.border.strong")
    }
    delegate: MenuItem {
        id: item
        implicitHeight: menu.ui.geometry.control_height + 4
        leftPadding: 12
        rightPadding: 12
        contentItem: Row {
            spacing: 12
            Text {
                text: item.text
                color: item.enabled ? menu.ui.color("color.text.primary") : menu.ui.color("color.text.disabled")
                font.family: menu.ui.typography.ui_family
                font.pointSize: menu.ui.typography.ui_size_pt
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        background: Rectangle {
            radius: menu.ui.geometry.radius_small
            color: item.highlighted && item.enabled ? menu.ui.color("color.surface.active") : "transparent"
        }
    }
}
