pragma ComponentBehavior: Bound

import QtQuick

// Interruptor dos popups da barra (Wi-Fi, Não perturbe): pílula na cor de destaque quando ligado,
// com a bolinha deslizando. Só desenha: quem o usa trata o clique.
Rectangle {
    id: pill

    property bool checked: false

    readonly property Style style: Style {}

    implicitWidth: 34
    implicitHeight: 20
    radius: height / 2
    color: checked ? style.accent : style.input
    border.color: style.borderSubtle
    border.width: 1

    Rectangle {
        width: pill.height - 6
        height: width
        radius: width / 2
        anchors.verticalCenter: parent.verticalCenter
        x: pill.checked ? pill.width - width - 3 : 3
        color: pill.checked ? pill.style.textOnAccent : pill.style.text
        Behavior on x {
            NumberAnimation {
                duration: 120
            }
        }
    }
}
