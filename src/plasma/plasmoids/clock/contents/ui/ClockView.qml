pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Relógio da área de trabalho: hora grande e fina, data por extenso e uma linha
// de progresso do dia. Sem fundo; o texto tem sombra para ler sobre o wallpaper.
Card {
    id: view

    property date now: new Date()
    property var locale: Qt.locale()

    readonly property real dayProgress: (now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds()) / 86400

    // "terça-feira, 15 de dezembro de 2026" -> "Terça-feira, 15 de Dezembro de 2026"
    function titleCase(text) {
        return text.split(" ").map(function (word) {
            return word.length > 2 ? word.charAt(0).toUpperCase() + word.slice(1) : word;
        }).join(" ");
    }

    // Sem cartão: o texto fica direto sobre o wallpaper.
    inset: 0
    spacing: style.gapTight

    Text {
        text: view.now.toLocaleTimeString(view.locale, "HH:mm")
        color: view.style.text
        font.family: view.style.uiFamily
        font.pixelSize: 76
        font.weight: Font.Light
        style: Text.Raised
        styleColor: "#40000000"
    }
    Text {
        text: view.titleCase(view.now.toLocaleDateString(view.locale, Locale.LongFormat))
        color: view.style.textSecondary
        font.family: view.style.uiFamily
        font.pointSize: view.style.uiSize + 1
        style: Text.Raised
        styleColor: "#40000000"
    }
    Rectangle {
        Layout.topMargin: view.style.gap
        Layout.preferredWidth: 128
        Layout.preferredHeight: 2
        radius: 1
        color: view.style.borderStrong

        Rectangle {
            width: parent.width * view.dayProgress
            height: parent.height
            radius: 1
            color: view.style.accent
        }
    }
}
