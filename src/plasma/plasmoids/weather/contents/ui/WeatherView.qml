pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Cartão "Clima": condição atual num círculo, temperatura grande, máxima e mínima do dia
// e previsão dos três dias seguintes. Sem cidade configurada, convida a configurar.
Card {
    id: view

    property bool configured: false
    // Resumo de WeatherData.summary(); null enquanto não há dados.
    property var report: null
    signal configure()

    readonly property WeatherData weather: WeatherData {}

    function tint(glyph) {
        switch (glyph) {
        case "sun":
        case "cloud-sun":
            return style.yellow;
        case "moon":
            return style.violet;
        case "rain":
        case "snow":
            return style.cyan;
        case "storm":
            return style.orange;
        default:
            return style.blue;
        }
    }

    CardHeader {
        glyph: view.report ? view.report.glyph : "cloud-sun"
        glyphColor: view.tint(glyph)
        title: "Clima"
        detail: view.report ? view.report.place : ""
        Layout.fillWidth: true
    }

    // Sem cidade ou carregando: uma linha de texto e, sem cidade, o botão de configurar.
    RowLayout {
        visible: view.report === null
        spacing: view.style.gap
        Layout.fillWidth: true

        Text {
            text: view.configured ? "Buscando a previsão…" : "Escolha a cidade da previsão."
            color: view.style.textMuted
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            wrapMode: Text.Wrap
            Layout.fillWidth: true
        }
        Rectangle {
            visible: !view.configured
            implicitWidth: configureLabel.implicitWidth + 2 * view.style.gapWide
            implicitHeight: view.style.controlHeight
            radius: view.style.radiusSmall
            color: configureMouse.containsMouse ? view.style.active : view.style.input
            border.color: view.style.borderStrong

            Text {
                id: configureLabel
                anchors.centerIn: parent
                text: "Configurar"
                color: view.style.text
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
            }
            MouseArea {
                id: configureMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.configure()
            }
        }
    }

    RowLayout {
        visible: view.report !== null
        spacing: view.style.gapWide
        Layout.fillWidth: true

        Rectangle {
            Layout.preferredWidth: 52
            Layout.preferredHeight: 52
            radius: width / 2
            color: view.style.cardRaised
            border.color: view.style.borderSubtle

            Glyph {
                anchors.centerIn: parent
                width: 28
                height: 28
                name: view.report ? view.report.glyph : ""
                color: view.tint(name)
            }
        }
        ColumnLayout {
            spacing: 0
            Layout.fillWidth: true

            Text {
                text: view.report ? view.weather.degrees(view.report.temperature) : ""
                color: view.style.text
                font.family: view.style.uiFamily
                font.pixelSize: 30
                font.weight: Font.Light
            }
            Text {
                text: view.report ? view.report.condition : ""
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
        ColumnLayout {
            spacing: view.style.gapTight
            Layout.alignment: Qt.AlignVCenter | Qt.AlignRight

            Repeater {
                model: view.report ? [
                    { glyph: "arrow-up", value: view.report.high },
                    { glyph: "arrow-down", value: view.report.low }
                ] : []
                delegate: RowLayout {
                    id: extreme
                    required property var modelData
                    spacing: view.style.gapTight
                    Layout.alignment: Qt.AlignRight

                    Glyph {
                        name: extreme.modelData.glyph
                        color: view.style.textMuted
                        lineWidth: 2
                        Layout.preferredWidth: 12
                        Layout.preferredHeight: 12
                    }
                    Text {
                        text: view.weather.degrees(extreme.modelData.value)
                        color: view.style.textSecondary
                        font.family: view.style.monoFamily
                        font.pointSize: view.style.smallSize
                    }
                }
            }
        }
    }

    // Previsão: três colunas de mesma largura, separadas do bloco atual por uma linha.
    Rectangle {
        visible: view.report !== null && view.report.days.length > 0
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
    }
    RowLayout {
        visible: view.report !== null && view.report.days.length > 0
        spacing: 0
        Layout.fillWidth: true

        Repeater {
            model: view.report ? view.report.days : []
            delegate: ColumnLayout {
                id: day
                required property var modelData
                spacing: view.style.gap
                Layout.fillWidth: true
                Layout.preferredWidth: 1

                Text {
                    text: day.modelData.day
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                    horizontalAlignment: Text.AlignHCenter
                    Layout.fillWidth: true
                }
                Glyph {
                    name: day.modelData.glyph
                    color: view.tint(name)
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 24
                    Layout.preferredHeight: 24
                }
                // Máxima em destaque e mínima apagada, como nos apps de clima.
                Text {
                    text: view.weather.degrees(day.modelData.high)
                        + " <font color=\"" + view.style.textMuted + "\">" + view.weather.degrees(day.modelData.low) + "</font>"
                    textFormat: Text.StyledText
                    color: view.style.textSecondary
                    font.family: view.style.monoFamily
                    font.pointSize: view.style.smallSize
                    horizontalAlignment: Text.AlignHCenter
                    Layout.fillWidth: true
                }
            }
        }
    }
}
