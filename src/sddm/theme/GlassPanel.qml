// Superfície de vidro: o fundo desfocado atrás do painel, coberto pela superfície do tema
// com a opacidade do modo (a mesma dos menus do Plasma, validada para contraste sobre o
// pior fundo). No Solid, ou sem aceleração gráfica, fica só a superfície opaca.
//
// `area` é o retângulo do painel nas coordenadas de `backdrop`: quem usa o painel o
// informa, porque mapToItem não é reavaliado quando um ancestral se move.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Effects

Item {
    id: root

    required property Style style
    property Item backdrop
    property rect area
    property real radius: style.radiusLarge
    property bool shadow: true

    readonly property bool hardware: GraphicsInfo.api !== GraphicsInfo.Software
    readonly property bool glass: style.blur && hardware && backdrop !== null

    RectangularShadow {
        anchors.fill: parent
        visible: root.shadow && root.hardware
        radius: root.radius
        offset.y: 10
        blur: 36
        spread: 0
        color: Qt.rgba(root.style.shadow.r, root.style.shadow.g, root.style.shadow.b, 0.55)
    }

    MultiEffect {
        anchors.fill: parent
        visible: root.glass
        source: ShaderEffectSource {
            sourceItem: root.backdrop
            sourceRect: root.area
            live: true
        }
        autoPaddingEnabled: false
        blurEnabled: true
        blur: 1.0
        blurMax: 48
        saturation: 0.15
        maskEnabled: true
        maskSource: mask
    }

    Rectangle {
        id: mask

        anchors.fill: parent
        radius: root.radius
        visible: false
        layer.enabled: true
    }

    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: root.style.surface
        opacity: root.glass ? root.style.surfaceOpacity : 1
    }

    // Borda fina e um brilho no alto, como a luz pegando na quina do vidro.
    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: "transparent"
        border.width: 1
        border.color: root.style.borderStrong
        opacity: 0.8
    }

    Rectangle {
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: root.radius; rightMargin: root.radius; topMargin: 1 }
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.5; color: Qt.rgba(root.style.text.r, root.style.text.g, root.style.text.b, 0.18) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }
}
