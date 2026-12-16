pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Seletor de áreas de trabalho em pílula: números, a ativa destacada com um ponto violeta.
Rectangle {
    id: view

    property int count: 1
    property int current: 0
    signal activate(int index)

    readonly property Style style: Style {}

    // Área vizinha da atual, dando a volta nas pontas (direction: +1 ou -1).
    function neighbour(direction) {
        return (view.current + direction + view.count) % view.count;
    }

    // Rolagem acumulada: um "clique" de roda (120) troca uma área; o touchpad manda muitos
    // pedaços pequenos, que só trocam quando somam um clique.
    property real wheelRest: 0
    function scroll(delta) {
        view.wheelRest += delta;
        if (Math.abs(view.wheelRest) < 120) {
            return;
        }
        const direction = view.wheelRest < 0 ? 1 : -1;
        view.wheelRest = 0;
        view.activate(view.neighbour(direction));
    }

    implicitWidth: row.implicitWidth + 2 * style.gapTight
    implicitHeight: 26
    radius: style.radiusSmall
    color: style.card
    border.color: style.borderSubtle
    border.width: 1

    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: view.style.gapTight / 2

        Repeater {
            model: view.count
            delegate: Rectangle {
                id: item
                required property int index
                readonly property bool isCurrent: index === view.current

                implicitWidth: label.implicitWidth + 2 * view.style.gap + (isCurrent ? dot.implicitWidth + view.style.gapTight : 0)
                implicitHeight: 20
                radius: view.style.radiusSmall - 2
                color: isCurrent ? view.style.active : (mouse.containsMouse ? view.style.cardRaised : "transparent")

                RowLayout {
                    anchors.centerIn: parent
                    spacing: view.style.gapTight

                    Text {
                        id: label
                        text: item.index + 1
                        color: item.isCurrent ? view.style.text : view.style.textMuted
                        font.family: view.style.uiFamily
                        font.pointSize: view.style.smallSize
                        font.weight: item.isCurrent ? Font.DemiBold : Font.Normal
                    }
                    Rectangle {
                        id: dot
                        visible: item.isCurrent
                        implicitWidth: 4
                        implicitHeight: 4
                        radius: 2
                        color: view.style.accent
                    }
                }
                MouseArea {
                    id: mouse
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: view.activate(item.index)
                }
            }
        }
    }

    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: function (event) {
            view.scroll(event.angleDelta.y);
        }
    }
}
