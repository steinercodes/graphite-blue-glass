pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Linha de menu dos popups da barra superior: ícone tingido e texto, com destaque ao passar o mouse.
Rectangle {
    id: row

    property string glyph: ""
    property color glyphColor: style.textSecondary
    property string label: ""
    property color labelColor: style.text
    signal activated()

    readonly property Style style: Style {}

    implicitWidth: content.implicitWidth + 24
    implicitHeight: 32
    radius: style.radiusSmall
    color: mouse.containsMouse || activeFocus ? style.active : "transparent"
    activeFocusOnTab: true

    Keys.onReturnPressed: row.activated()
    Keys.onEnterPressed: row.activated()
    Keys.onSpacePressed: row.activated()

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 12
        spacing: 10

        Glyph {
            name: row.glyph
            color: row.glyphColor
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
        }
        Text {
            text: row.label
            color: row.labelColor
            font.family: row.style.uiFamily
            font.pointSize: row.style.uiSize
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: row.activated()
    }
}
