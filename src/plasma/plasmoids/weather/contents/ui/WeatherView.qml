pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Cartão "Clima": condição atual num círculo, temperatura grande, máxima e mínima do dia
// e previsão dos três dias seguintes. Sem cidade configurada, convida a configurar.
Card {
    id: view

    property bool configured: false
    // Resumo de WeatherData.summary(); null enquanto não há dados.
    property var report: null
    signal configure()

    readonly property WeatherData weather: WeatherData {}
    // Sem dados, a previsão é montada com este exemplo, invisível, para o cartão ter a mesma
    // altura e o cabeçalho ficar no mesmo lugar nos dois estados.
    readonly property var placeholder: ({
            place: "",
            temperature: 0,
            condition: " ",
            glyph: "cloud",
            high: 0,
            low: 0,
            days: [0, 1, 2].map(() => ({ day: " ", glyph: "cloud", high: 0, low: 0 }))
        })
    readonly property var shown: report !== null ? report : placeholder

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
        title: S.t("Clima")
        detail: view.report ? view.report.place : ""
        Layout.fillWidth: true
    }

    Item {
        Layout.fillWidth: true
        implicitHeight: body.implicitHeight

        ColumnLayout {
            id: body
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: view.style.gapWide
            opacity: view.report !== null ? 1 : 0

            Behavior on opacity {
                NumberAnimation { duration: 160 }
            }

            RowLayout {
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
                        name: view.shown.glyph
                        color: view.tint(name)
                    }
                }
                ColumnLayout {
                    spacing: 0
                    Layout.fillWidth: true

                    Text {
                        text: view.weather.degrees(view.shown.temperature)
                        color: view.style.text
                        font.family: view.style.uiFamily
                        font.pixelSize: 30
                        font.weight: Font.Light
                    }
                    Text {
                        text: view.shown.condition
                        textFormat: Text.PlainText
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
                        model: [
                            { glyph: "arrow-up", value: view.shown.high },
                            { glyph: "arrow-down", value: view.shown.low }
                        ]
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
                visible: view.shown.days.length > 0
                color: view.style.borderSubtle
                Layout.fillWidth: true
                Layout.preferredHeight: 1
            }
            RowLayout {
                visible: view.shown.days.length > 0
                spacing: 0
                Layout.fillWidth: true

                Repeater {
                    model: view.shown.days
                    delegate: ColumnLayout {
                        id: day
                        required property var modelData
                        spacing: view.style.gap
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        Text {
                            text: day.modelData.day
                            textFormat: Text.PlainText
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

        // Sem cidade ou carregando: ícone, texto e, sem cidade, o botão de configurar,
        // centralizados no espaço da previsão.
        ColumnLayout {
            anchors.centerIn: parent
            width: parent.width
            visible: view.report === null
            spacing: view.style.gap

            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 52
                Layout.preferredHeight: 52
                radius: width / 2
                color: view.style.cardRaised
                border.color: view.style.borderSubtle

                Glyph {
                    anchors.centerIn: parent
                    width: 28
                    height: 28
                    name: "cloud-sun"
                    color: view.tint(name)
                }
            }

            Text {
                text: view.configured ? S.t("Buscando a previsão…") : S.t("Escolha a cidade da previsão.")
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                Layout.fillWidth: true
            }
            Rectangle {
                visible: !view.configured
                Layout.alignment: Qt.AlignHCenter
                implicitWidth: configureLabel.implicitWidth + 2 * view.style.gapWide
                implicitHeight: view.style.controlHeight
                radius: view.style.radiusSmall
                color: configureMouse.containsMouse ? view.style.active : view.style.input
                border.color: view.style.borderStrong

                Text {
                    id: configureLabel
                    anchors.centerIn: parent
                    text: S.t("Configurar")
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
    }
}
