pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Effects

// Superfície do shell na prévia: o fundo desfocado por trás (como o blur do KWin, quando o
// modo usa blur), a cor da superfície com a opacidade do modo e uma borda de 1 px.
Item {
    id: surface

    required property Item backdrop
    property color color: "black"
    property real surfaceOpacity: 1
    property bool blur: false
    property real radius: 0
    property color borderColor: "transparent"
    default property alias content: inner.data

    // Fundo desfocado, arredondado pela máscara. Exige o renderizador com shaders (GPU); no
    // renderizador por software a camada não aparece e a superfície fica só com a cor.
    Item {
        anchors.fill: parent
        visible: surface.blur && surface.surfaceOpacity < 1
        layer.enabled: visible
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: mask
        }

        ShaderEffectSource {
            anchors.fill: parent
            sourceItem: surface.backdrop
            // A superfície e o fundo são filhos da mesma prévia, com a mesma origem.
            sourceRect: Qt.rect(surface.x, surface.y, surface.width, surface.height)
        }
    }
    Rectangle {
        id: mask
        anchors.fill: parent
        radius: surface.radius
        visible: false
        layer.enabled: true
    }

    Rectangle {
        anchors.fill: parent
        radius: surface.radius
        color: Qt.alpha(surface.color, surface.surfaceOpacity)
        border.width: 1
        border.color: surface.borderColor
    }

    Item {
        id: inner
        anchors.fill: parent
    }
}
