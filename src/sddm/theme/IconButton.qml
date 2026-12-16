// Botão redondo translúcido com ícone; o nome aparece embaixo ao passar o mouse ou com o foco.
pragma ComponentBehavior: Bound

import QtQuick

Item {
    id: root

    required property Style style
    required property string fontFamily
    property string glyph
    property string label
    property real unit: 1

    signal clicked

    implicitWidth: Math.round(44 * unit)
    implicitHeight: implicitWidth
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.onPressAction: root.clicked()
    Keys.onReturnPressed: root.clicked()
    Keys.onEnterPressed: root.clicked()
    Keys.onSpacePressed: root.clicked()

    readonly property bool lit: area.containsMouse || activeFocus

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: root.lit ? root.style.active : root.style.surface
        opacity: root.lit ? 0.95 : 0.6
        border.width: root.activeFocus ? 2 : 1
        border.color: root.activeFocus ? root.style.focus : root.style.borderStrong

        Behavior on opacity {
            NumberAnimation { duration: 160 }
        }
    }

    Glyph {
        anchors.centerIn: parent
        width: Math.round(20 * root.unit)
        height: width
        name: root.glyph
        color: root.style.text
    }

    Text {
        anchors { top: parent.bottom; topMargin: Math.round(8 * root.unit); horizontalCenter: parent.horizontalCenter }
        text: root.label
        color: root.style.textSecondary
        font.family: root.fontFamily
        font.pixelSize: Math.round(13 * root.unit)
        opacity: root.lit ? 1 : 0
        textFormat: Text.PlainText

        Behavior on opacity {
            NumberAnimation { duration: 160 }
        }
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
