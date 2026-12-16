// Hora grande e data por extenso, no alto da tela. O formato segue o idioma do sistema;
// em português, "terça-feira, 16 de dezembro".
pragma ComponentBehavior: Bound

import QtQuick

Column {
    id: root

    required property Style style
    required property string fontFamily
    property real unit: 1
    property date now: new Date()

    function dateText(when: date): string {
        const locale = Qt.locale()
        const format = locale.name.startsWith("pt") ? "dddd, d 'de' MMMM" : "dddd, d MMMM"
        return locale.toString(when, format)
    }

    spacing: Math.round(4 * unit)

    Timer {
        interval: 1000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: root.now = new Date()
    }

    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        text: Qt.locale().toString(root.now, "HH:mm")
        color: root.style.text
        font.family: root.fontFamily
        font.pixelSize: Math.round(124 * root.unit)
        font.weight: Font.ExtraLight
        font.letterSpacing: Math.round(-2 * root.unit)
        textFormat: Text.PlainText
        Accessible.role: Accessible.StaticText
        Accessible.name: text
    }

    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        text: root.dateText(root.now)
        color: root.style.textSecondary
        font.family: root.fontFamily
        font.pixelSize: Math.round(22 * root.unit)
        font.weight: Font.Normal
        textFormat: Text.PlainText
        Accessible.role: Accessible.StaticText
        Accessible.name: text
    }
}
