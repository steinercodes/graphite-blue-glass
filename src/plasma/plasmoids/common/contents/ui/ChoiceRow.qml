pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Linha de escolha dos popups da barra (saída de áudio, conexão de rede): glifo, nome e um
// detalhe apagado, com a marca de seleção à direita quando é a escolhida.
Rectangle {
    id: row

    property string glyph: ""
    property string label: ""
    property string detail: ""
    property bool checked: false
    signal activated()

    readonly property Style style: Style {}

    implicitWidth: content.implicitWidth + 2 * style.gap
    implicitHeight: detail.length > 0 ? 40 : 32
    radius: style.radiusSmall
    color: mouse.containsMouse || activeFocus ? style.active : "transparent"
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: row.label
    Accessible.description: row.detail
    Accessible.checkable: true
    Accessible.checked: row.checked
    Accessible.onPressAction: row.activated()

    Keys.onReturnPressed: row.activated()
    Keys.onEnterPressed: row.activated()
    Keys.onSpacePressed: row.activated()

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.leftMargin: row.style.gap
        anchors.rightMargin: row.style.gap
        spacing: row.style.gap

        Glyph {
            visible: row.glyph.length > 0
            name: row.glyph
            color: row.checked ? row.style.accent : row.style.textSecondary
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
        }
        ColumnLayout {
            spacing: 0
            Layout.fillWidth: true

            // Texto puro: nomes de aparelhos e de redes vêm de fora.
            Text {
                text: row.label
                textFormat: Text.PlainText
                color: row.style.text
                font.family: row.style.uiFamily
                font.pointSize: row.style.uiSize
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Text {
                text: row.detail
                textFormat: Text.PlainText
                visible: text.length > 0
                color: row.style.textMuted
                font.family: row.style.uiFamily
                font.pointSize: row.style.smallSize
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
        Glyph {
            visible: row.checked
            name: "check"
            color: row.style.accent
            lineWidth: 2
            Layout.preferredWidth: 14
            Layout.preferredHeight: 14
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: row.activated()
    }
}
