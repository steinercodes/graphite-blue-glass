pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Cartão "Rede": nome da conexão, download e upload em fonte monoespaçada e o gráfico do download.
Card {
    id: view

    property string connection: ""
    property real download: NaN   // bytes por segundo
    property real upload: NaN
    property var history: []

    function rate(bytes) {
        if (isNaN(bytes)) {
            return "–";
        }
        var kib = bytes / 1024;
        if (kib >= 1024) {
            return (kib / 1024).toLocaleString(Qt.locale(), "f", 1) + " MiB/s";
        }
        return kib.toLocaleString(Qt.locale(), "f", 1) + " KiB/s";
    }

    CardHeader {
        glyph: "wifi"
        glyphColor: view.style.cyan
        title: S.t("Rede")
        detail: view.connection
        Layout.fillWidth: true
    }

    ColumnLayout {
        spacing: view.style.gap
        Layout.fillWidth: true

        Repeater {
            model: [
                { glyph: "arrow-down", label: S.t("Download"), value: view.download },
                { glyph: "arrow-up", label: S.t("Upload"), value: view.upload }
            ]
            delegate: RowLayout {
                id: line
                required property var modelData
                spacing: view.style.gap
                Layout.fillWidth: true

                Glyph {
                    name: line.modelData.glyph
                    color: view.style.cyan
                    lineWidth: 2
                    Layout.preferredWidth: 14
                    Layout.preferredHeight: 14
                }
                Text {
                    text: line.modelData.label
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                    Layout.fillWidth: true
                }
                Text {
                    text: view.rate(line.modelData.value)
                    color: view.style.text
                    font.family: view.style.monoFamily
                    font.pointSize: view.style.smallSize
                }
            }
        }
    }

    Sparkline {
        values: view.history
        color: view.style.accent
        Layout.fillWidth: true
        Layout.preferredHeight: 48
    }
}
