pragma ComponentBehavior: Bound

import QtQuick

// Sino da barra superior: um ponto da cor de destaque quando há notificação nova e o sino
// cortado com o Não perturbe ligado. Clique abre o histórico; o botão do meio liga e desliga o
// Não perturbe.
Item {
    id: bell

    property bool open: false
    property bool unread: false
    property bool quiet: false
    signal clicked()
    signal middleClicked()

    readonly property Style style: Style {}

    implicitWidth: 28
    implicitHeight: 24

    Rectangle {
        anchors.fill: parent
        radius: bell.style.radiusSmall
        color: bell.open || mouse.containsMouse ? bell.style.active : "transparent"
    }
    Glyph {
        objectName: "glyph"
        anchors.centerIn: parent
        width: 16
        height: 16
        name: bell.quiet ? "bell-off" : "bell"
        color: bell.open || mouse.containsMouse ? bell.style.text : bell.style.textSecondary
    }
    Rectangle {
        objectName: "unread"
        visible: bell.unread && !bell.quiet
        x: parent.width / 2 + 3
        y: 3
        width: 7
        height: 7
        radius: 3.5
        color: bell.style.accent
        border.width: 1
        border.color: bell.style.panel
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: function (event) {
            if (event.button === Qt.MiddleButton) {
                bell.middleClicked();
            } else {
                bell.clicked();
            }
        }
    }
}
