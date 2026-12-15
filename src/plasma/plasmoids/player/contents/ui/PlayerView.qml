pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQuick.Effects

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
                text: view.hasPlayer ? (view.title || "Sem título") : "Nada tocando"
                color: view.hasPlayer ? view.style.text : view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
                font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Text {
                text: [view.artist, view.album].filter(function (part) { return part.length > 0; }).join(" · ")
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
            model: [
                { glyph: "shuffle", action: "shuffle", enabled: view.hasPlayer, on: view.shuffle },
                { glyph: "prev", action: "previous", enabled: view.canPrevious, on: false },
                { glyph: view.playing ? "pause" : "play", action: "play", enabled: view.hasPlayer, on: false },
                { glyph: "next", action: "next", enabled: view.canNext, on: false },
                { glyph: "repeat", action: "repeat", enabled: view.hasPlayer, on: view.repeat }
            ]
            delegate: Item {
                id: button
                required property var modelData
                required property int index
                readonly property bool main: modelData.action === "play"

                x: index * (controls.width - controls.size) / 4
                width: controls.size
                height: controls.size

                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: button.main ? view.style.active : (mouse.containsMouse && button.modelData.enabled ? view.style.cardRaised : "transparent")
                }
                Glyph {
                    anchors.centerIn: parent
                    width: button.main ? 16 : 18
                    height: width
                    name: button.modelData.glyph
                    color: !button.modelData.enabled ? view.style.textDisabled
                        : button.modelData.on ? view.style.accent : view.style.textSecondary
                }
                MouseArea {
                    id: mouse
                    anchors.fill: parent
                    hoverEnabled: true
                    enabled: button.modelData.enabled
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        switch (button.modelData.action) {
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
