pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Data e hora da barra superior: "Ter, 15 de Dez" e a hora em negrito, numa pílula quando o
// popup está aberto ou com o mouse em cima.
Item {
    id: view

    property date now: new Date()
    property var locale: Qt.locale()
    // Padrão de data do Qt (QLocale::toString): cada idioma traduz o seu.
    property string dateFormat: S.t("ddd, d 'de' MMM")
    property bool open: false
    signal clicked()

    readonly property Style style: Style {}

    // "ter., 15 de dez." -> "Ter, 15 de Dez"
    function tidy(text) {
        return text.split(" ").map(function (word) {
            var clean = word.replace(/\.(,?)$/, "$1");
            return clean.length > 2 ? clean.charAt(0).toUpperCase() + clean.slice(1) : clean;
        }).join(" ");
    }

    implicitWidth: row.implicitWidth + 2 * style.gap
    implicitHeight: 24

    Rectangle {
        anchors.fill: parent
        radius: view.style.radiusSmall
        color: view.open || mouse.containsMouse ? view.style.active : "transparent"
    }
    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: view.style.gap

        Text {
            objectName: "date"
            text: view.tidy(view.now.toLocaleDateString(view.locale, view.dateFormat))
            color: view.style.text
            font.family: view.style.uiFamily
            font.pointSize: view.style.uiSize
        }
        Text {
            objectName: "time"
            text: view.now.toLocaleTimeString(view.locale, "HH:mm")
            color: view.style.text
            font.family: view.style.uiFamily
            font.pointSize: view.style.uiSize
            font.weight: Font.Bold
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        onClicked: view.clicked()
    }
}
