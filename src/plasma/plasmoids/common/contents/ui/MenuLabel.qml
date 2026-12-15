pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Botão compacto da barra superior ("Locais", "Sistema"): texto e uma seta para baixo.
Item {
    id: label

    property string text: ""
    property bool open: false
    signal clicked()

    readonly property Style style: Style {}

    implicitWidth: row.implicitWidth + 2 * style.gap
    implicitHeight: 24

    Rectangle {
        anchors.fill: parent
        radius: label.style.radiusSmall
        color: label.open || mouse.containsMouse ? label.style.active : "transparent"
    }
    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: label.style.gapTight

        Text {
            text: label.text
            color: label.open || mouse.containsMouse ? label.style.text : label.style.textSecondary
            font.family: label.style.uiFamily
            font.pointSize: label.style.uiSize
        }
        Glyph {
            name: "chev-down"
            color: label.style.textMuted
            lineWidth: 2
            Layout.preferredWidth: 12
            Layout.preferredHeight: 12
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        onClicked: label.clicked()
    }
}
