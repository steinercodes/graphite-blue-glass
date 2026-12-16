pragma ComponentBehavior: Bound

import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore

// Um item do dock: cartão tingido pela cor dominante do ícone (ou por `glyphColor`, nos
// cartões com glifo próprio) e o indicador do lado da borda da tela: ponto para janela
// aberta, traço violeta para a ativa, ponto laranja para quem pede atenção.
Item {
    id: tile

    property var iconSource: ""
    property string glyph: ""
    property color glyphColor: style.textSecondary
    property string label: ""
    property bool open: false
    property bool active: false
    property bool attention: false
    property string edge: "bottom"   // bottom | left | right | top
    signal clicked()
    signal middleClicked()
    signal menuRequested()

    readonly property Style style: Style {}
    readonly property bool vertical: edge === "left" || edge === "right"
    // Faixa do indicador entre o cartão e a borda da tela.
    readonly property int band: style.gap
    readonly property int tileSize: style.dockSize - band
    readonly property color tint: glyph.length > 0 ? glyphColor
        : colors.dominant.valid ? colors.dominant : style.textMuted
    readonly property bool hovered: mouse.containsMouse

    implicitWidth: vertical ? style.dockSize : tileSize
    implicitHeight: vertical ? tileSize : style.dockSize

    Kirigami.ImageColors {
        id: colors
        source: tile.glyph.length > 0 ? "" : tile.iconSource
        Component.onCompleted: update()
        onSourceChanged: update()
    }

    Rectangle {
        id: card
        width: tile.tileSize
        height: tile.tileSize
        x: tile.edge === "left" ? tile.band : 0
        y: tile.edge === "top" ? tile.band : 0
        radius: tile.style.radiusMedium
        // Fundo: a superfície elevada puxada para o matiz do app; mais claro sob o mouse.
        color: Qt.tint(tile.style.cardRaised, Qt.rgba(tile.tint.r, tile.tint.g, tile.tint.b, tile.hovered ? 0.30 : 0.20))
        border.width: 1
        border.color: Qt.tint(tile.style.borderStrong, Qt.rgba(tile.tint.r, tile.tint.g, tile.tint.b, 0.30))
        scale: mouse.pressed ? 0.94 : 1

        Behavior on color {
            ColorAnimation { duration: 120 }
        }
        Behavior on scale {
            NumberAnimation { duration: 90 }
        }

        // Fio claro no topo, como na referência.
        Rectangle {
            anchors.top: parent.top
            anchors.topMargin: 1
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width - 2 * parent.radius
            height: 1
            color: Qt.rgba(1, 1, 1, 0.10)
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.round(tile.tileSize * 0.65)
            height: width
            visible: tile.glyph.length === 0
            source: tile.iconSource
        }
        Glyph {
            anchors.centerIn: parent
            width: Math.round(tile.tileSize * 0.5)
            height: width
            visible: tile.glyph.length > 0
            name: tile.glyph
            color: tile.glyphColor
        }
    }

    // Indicador centralizado na faixa entre o cartão e a borda.
    Rectangle {
        visible: tile.open || tile.attention
        readonly property int length: tile.active ? 12 : 4
        width: tile.vertical ? 4 : length
        height: tile.vertical ? length : 4
        radius: 2
        color: tile.attention ? tile.style.orange : tile.active ? tile.style.accent : tile.style.textMuted
        x: tile.edge === "left" ? (tile.band - width) / 2
            : tile.edge === "right" ? tile.tileSize + (tile.band - width) / 2
            : (tile.tileSize - width) / 2
        y: tile.edge === "top" ? (tile.band - height) / 2
            : tile.edge === "bottom" ? tile.tileSize + (tile.band - height) / 2
            : (tile.tileSize - height) / 2

        Behavior on width {
            NumberAnimation { duration: 120 }
        }
        Behavior on height {
            NumberAnimation { duration: 120 }
        }
    }

    // Dica com o nome do app; o MouseArea dentro dela recebe cliques e hover.
    PlasmaCore.ToolTipArea {
        anchors.fill: card
        mainText: tile.label
        textFormat: Text.PlainText // o nome vem do .desktop do app
        active: tile.label.length > 0

        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
            onClicked: function (event) {
                if (event.button === Qt.MiddleButton) {
                    tile.middleClicked();
                } else if (event.button === Qt.RightButton) {
                    tile.menuRequested();
                } else {
                    tile.clicked();
                }
            }
        }
    }
}
