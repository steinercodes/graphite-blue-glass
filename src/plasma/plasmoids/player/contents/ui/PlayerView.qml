pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import "Strings.js" as S

// Cartão do player: capa, faixa e artista, barra de progresso e cinco controles.
Card {
    id: view

    property bool hasPlayer: false
    property string title: ""
    property string artist: ""
    property string album: ""
    property url artUrl: ""
    property bool playing: false
    property real position: 0     // ms
    property real length: 0       // ms
    property bool canPrevious: false
    property bool canNext: false
    property bool shuffle: false
    property bool repeat: false

    signal playPause()
    signal previous()
    signal next()
    signal toggleShuffle()
    signal toggleRepeat()
    signal raise()

    RowLayout {
        spacing: view.style.gapWide
        Layout.fillWidth: true

        Item {
            Layout.preferredWidth: 52
            Layout.preferredHeight: 52

            Rectangle {
                id: coverFrame
                anchors.fill: parent
                radius: view.style.radiusMedium
                gradient: Gradient {
                    GradientStop { position: 0; color: view.style.active }
                    GradientStop { position: 1; color: view.style.cardRaised }
                }
                Glyph {
                    anchors.centerIn: parent
                    width: 20
                    height: 20
                    name: "music"
                    color: view.style.textMuted
                    visible: cover.status !== Image.Ready
                }
            }
            Image {
                id: cover
                anchors.fill: parent
                source: view.artUrl
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                visible: false
            }
            Rectangle {
                id: coverMask
                anchors.fill: parent
                radius: view.style.radiusMedium
                visible: false
                layer.enabled: true
            }
            MultiEffect {
                anchors.fill: parent
                source: cover
                maskEnabled: true
                maskSource: coverMask
                visible: cover.status === Image.Ready
            }
            MouseArea {
                anchors.fill: parent
                enabled: view.hasPlayer
                cursorShape: Qt.PointingHandCursor
                onClicked: view.raise()
            }
        }

        ColumnLayout {
            spacing: view.style.gapTight
            Layout.fillWidth: true

            Text {
                // Título, artista e álbum vêm do app que toca (um site, no navegador): texto puro.
                text: view.hasPlayer ? (view.title || S.t("Sem título")) : S.t("Nada tocando")
                textFormat: Text.PlainText
                color: view.hasPlayer ? view.style.text : view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
                font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Text {
                text: [view.artist, view.album].filter(function (part) { return part.length > 0; }).join(" · ")
                textFormat: Text.PlainText
                visible: text.length > 0
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 3
        radius: 1.5
        color: view.style.borderStrong

        Rectangle {
            width: view.length > 0 ? parent.width * Math.min(1, view.position / view.length) : 0
            height: parent.height
            radius: parent.radius
            color: view.style.accent
        }
    }

    // Controles distribuídos de borda a borda: o primeiro e o último alinham com a capa e a barra.
    Item {
        id: controls
        readonly property int size: 32
        Layout.fillWidth: true
        Layout.preferredHeight: size

        Repeater {
            // Modelo fixo: com os estados no modelo, cada play/pause recriaria os cinco botões
            // (inclusive o que acabou de ser clicado).
            model: ["shuffle", "previous", "play", "next", "repeat"]
            delegate: Item {
                id: button
                required property string modelData
                required property int index
                readonly property string action: modelData
                readonly property bool main: action === "play"
                readonly property string glyph: main ? (view.playing ? "pause" : "play") : action === "previous" ? "prev" : action
                readonly property bool usable: action === "previous" ? view.canPrevious : action === "next" ? view.canNext : view.hasPlayer
                readonly property bool on: action === "shuffle" ? view.shuffle : action === "repeat" ? view.repeat : false

                x: index * (controls.width - controls.size) / 4
                width: controls.size
                height: controls.size

                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: button.main ? view.style.active : (mouse.containsMouse && button.usable ? view.style.cardRaised : "transparent")
                }
                Glyph {
                    anchors.centerIn: parent
                    width: button.main ? 16 : 18
                    height: width
                    name: button.glyph
                    color: !button.usable ? view.style.textDisabled
                        : button.on ? view.style.accent : view.style.textSecondary
                }
                MouseArea {
                    id: mouse
                    anchors.fill: parent
                    hoverEnabled: true
                    enabled: button.usable
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        switch (button.action) {
                        case "shuffle": view.toggleShuffle(); break;
                        case "previous": view.previous(); break;
                        case "play": view.playPause(); break;
                        case "next": view.next(); break;
                        case "repeat": view.toggleRepeat(); break;
                        }
                    }
                }
            }
        }
    }
}
