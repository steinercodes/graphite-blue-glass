// Fundo: o papel de parede "Noite na serra" já em PNG (gerado no build), aberto de forma
// síncrona: aparece no primeiro quadro, em ~20 ms, sem tela vazia nem transição. Escolhe o
// tamanho mais próximo da tela (2560x1080 ou 5120x2160). Se a imagem faltar, fica o céu em
// degradê. Faixas escuras suaves no alto e embaixo dão leitura ao relógio e à barra inferior.
pragma ComponentBehavior: Bound

import QtQuick

Item {
    id: root

    required property Style style
    // Pixels de verdade da tela: em escala 2, uma tela de 1920x1080 lógicos pede a imagem 4K.
    property real pixelRatio: Screen.devicePixelRatio
    readonly property bool large: Math.max(width / 2560, height / 1080) * pixelRatio > 1.25
    property url source: Qt.resolvedUrl(large ? "background-5120x2160.png" : "background-2560x1080.png")
    readonly property bool ready: wallpaper.status === Image.Ready

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: root.style.ink }
            GradientStop { position: 0.58; color: root.style.night }
            GradientStop {
                position: 1.0
                color: Qt.tint(root.style.night, Qt.rgba(root.style.glow.r, root.style.glow.g, root.style.glow.b, 0.22))
            }
        }
    }

    Image {
        id: wallpaper

        anchors.fill: parent
        source: root.source
        asynchronous: false
        cache: false
        fillMode: Image.PreserveAspectCrop
        smooth: true
        visible: root.ready
    }

    Rectangle {
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: parent.height * 0.42
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(root.style.ink.r, root.style.ink.g, root.style.ink.b, 0.35) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: parent.height * 0.3
        gradient: Gradient {
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(root.style.ink.r, root.style.ink.g, root.style.ink.b, 0.55) }
        }
    }
}
