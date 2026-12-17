pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Um aplicativo na grade do lançador: ícone num cartão tingido pela cor dominante dele (como
// no dock), nome e descrição. `highlighted` marca o item que Enter abre.
// Nome e descrição vêm dos arquivos .desktop e de runners: texto puro, nunca HTML (um <img> no nome
// faria o Plasma buscar a imagem na rede, verificado no Qt 6.12.1).
Item {
    id: card

    property var iconSource: ""
    property string title: ""
    property string description: ""
    // O .desktop do item; a busca o usa para abrir as páginas das Configurações no app do Matiz.
    property string url: ""
    property bool highlighted: false
    signal clicked()
    signal menuRequested()

    readonly property Style style: Style {}
    readonly property int tileSize: style.controlHeight + style.gap
    readonly property color tint: colors.dominant.valid ? colors.dominant : style.textMuted
    readonly property bool hovered: mouse.containsMouse

    Kirigami.ImageColors {
        id: colors
        source: card.iconSource
        Component.onCompleted: update()
        onSourceChanged: update()
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: card.style.gapTight
        radius: card.style.radiusMedium
        color: card.highlighted || card.hovered ? card.style.active : "transparent"

        Behavior on color {
            ColorAnimation { duration: 100 }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: card.style.gap
            anchors.rightMargin: card.style.gap
            spacing: card.style.gap

            Rectangle {
                Layout.preferredWidth: card.tileSize
                Layout.preferredHeight: card.tileSize
                radius: card.style.radiusMedium
                color: Qt.tint(card.style.cardRaised, Qt.rgba(card.tint.r, card.tint.g, card.tint.b, 0.20))
                border.width: 1
                border.color: Qt.tint(card.style.borderStrong, Qt.rgba(card.tint.r, card.tint.g, card.tint.b, 0.30))

                Kirigami.Icon {
                    anchors.centerIn: parent
                    width: Math.round(card.tileSize * 0.6)
                    height: width
                    source: card.iconSource
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2

                Text {
                    Layout.fillWidth: true
                    text: card.title
                    textFormat: Text.PlainText
                    color: card.style.text
                    elide: Text.ElideRight
                    font.family: card.style.uiFamily
                    font.pointSize: card.style.uiSize
                    font.weight: Font.DemiBold
                }
                Text {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: card.description
                    textFormat: Text.PlainText
                    color: card.style.textMuted
                    elide: Text.ElideRight
                    font.family: card.style.uiFamily
                    font.pointSize: card.style.smallSize
                }
            }
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: function (event) {
            if (event.button === Qt.RightButton) {
                card.menuRequested();
            } else {
                card.clicked();
            }
        }
    }
}
