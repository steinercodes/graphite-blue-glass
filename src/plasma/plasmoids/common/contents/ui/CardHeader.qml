pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Cabeçalho dos cartões: ícone tingido, título e um rótulo apagado à direita.
RowLayout {
    id: header

    property string glyph: ""
    property color glyphColor: style.accent
    property string title: ""
    property string detail: ""
    property bool detailClickable: false
    signal detailClicked()

    readonly property Style style: Style {}

    spacing: style.gap

    Glyph {
        name: header.glyph
        color: header.glyphColor
        Layout.preferredWidth: 16
        Layout.preferredHeight: 16
    }
    // Texto puro: o detalhe vem de fora (nome da rede, cidade do clima), e o Text do QML
    // interpretaria HTML, até buscando imagens na rede (verificado no Qt 6.12.1).
    Text {
        text: header.title
        textFormat: Text.PlainText
        color: header.style.text
        font.family: header.style.uiFamily
        font.pointSize: header.style.uiSize
        font.weight: Font.DemiBold
        elide: Text.ElideRight
        Layout.fillWidth: true
    }
    Text {
        text: header.detail
        textFormat: Text.PlainText
        visible: text.length > 0
        color: detailMouse.containsMouse ? header.style.text : header.style.textMuted
        font.family: header.style.uiFamily
        font.pointSize: header.style.smallSize
        elide: Text.ElideRight
        Layout.maximumWidth: 150

        MouseArea {
            id: detailMouse
            anchors.fill: parent
            enabled: header.detailClickable
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: header.detailClicked()
        }
    }
}
