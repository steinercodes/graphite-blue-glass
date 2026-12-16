pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Effects
import QtQuick.Layouts

// Prévia do tema com as cores e opacidades resolvidas pelo gerador. As superfícies do shell
// (barra, cartões, dock, dica) usam a opacidade do modo; as janelas de aplicativos são
// opacas nos dois modos, como no Breeze (ADR 0006).
Item {
    id: preview

    required property var theme
    property string mode: "glass"
    property url wallpaper: ""

    readonly property var colors: theme.colors || ({})
    readonly property var values: theme.values || ({})
    readonly property var alpha: theme.opacity ? theme.opacity[mode] : ({})
    readonly property bool blur: mode === "glass"
    readonly property real radiusLarge: values.geometry_radius_large || 12
    readonly property real radiusMedium: values.geometry_radius_medium || 8
    readonly property real radiusSmall: values.geometry_radius_small || 6
    readonly property string uiFamily: values.typography_ui_family || "sans-serif"

    function c(name) {
        return colors[name] || "magenta";
    }

    clip: true

    // Fundo: o wallpaper escolhido ou um gradiente com áreas claras, o pior caso do Glass.
    Item {
        id: backdropSource
        anchors.fill: parent
        visible: false

        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#2E4A6B" }
                GradientStop { position: 0.45; color: "#E8D9C4" }
                GradientStop { position: 1.0; color: "#1B2030" }
            }
        }
        Image {
            anchors.fill: parent
            source: preview.wallpaper
            fillMode: Image.PreserveAspectCrop
            visible: status === Image.Ready
            asynchronous: true
        }
    }
    MultiEffect {
        id: backdropBlurred
        anchors.fill: parent
        source: backdropSource
        blurEnabled: true
        blurMax: 64
        blur: 1.0
        visible: false
        layer.enabled: true
    }
    ShaderEffectSource {
        anchors.fill: parent
        sourceItem: backdropSource
    }

    // Barra superior.
    GlassSurface {
        id: topbar
        backdrop: backdropBlurred
        x: 0
        y: 0
        width: parent.width
        height: preview.values.layout_topbar_height || 36
        color: preview.c("color_surface_panel")
        surfaceOpacity: preview.alpha.panel
        blur: preview.blur
        borderColor: preview.c("color_border_subtle")

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 14

            Rectangle {
                implicitWidth: 14
                implicitHeight: 14
                radius: 4
                color: preview.c("color_accent_base")
            }
            Repeater {
                model: [i18n.t("Aplicativos"), i18n.t("Locais"), i18n.t("Sistema")]
                delegate: Text {
                    required property string modelData
                    text: modelData
                    color: preview.c("color_text_primary")
                    font.family: preview.uiFamily
                    font.pixelSize: 12
                }
            }
            Item { Layout.fillWidth: true }
            Text {
                // Uma data de exemplo, fixa, como a barra a mostraria.
                text: i18n.t("Ter, 15 de Dez")
                color: preview.c("color_text_secondary")
                font.family: preview.uiFamily
                font.pixelSize: 12
            }
            Text {
                text: "12:30"
                color: preview.c("color_text_primary")
                font.family: preview.uiFamily
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }
        }
    }

    // Janela de aplicativo (opaca).
    Rectangle {
        id: appWindow
        x: 18
        y: topbar.height + 18
        width: parent.width - 36
        height: Math.min(parent.height * 0.48, 300)
        radius: preview.radiusLarge
        color: preview.c("color_surface_window")
        border.color: preview.c("color_border_strong")
        clip: true

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 1
            spacing: 0

            // Barra de título.
            Rectangle {
                color: preview.c("color_surface_header")
                Layout.fillWidth: true
                Layout.preferredHeight: 32
                radius: preview.radiusLarge

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 12
                    text: i18n.t("Arquivos — Início")
                    color: preview.c("color_text_primary")
                    font.family: preview.uiFamily
                    font.pixelSize: 12
                    font.weight: Font.Medium
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    spacing: 8

                    Repeater {
                        model: ["color_window_button_minimize", "color_window_button_maximize", "color_window_button_close"]
                        delegate: Rectangle {
                            required property string modelData
                            width: 12
                            height: 12
                            radius: 6
                            color: preview.c(modelData)
                        }
                    }
                }
            }
            RowLayout {
                spacing: 0
                Layout.fillWidth: true
                Layout.fillHeight: true

                // Barra lateral com item selecionado.
                Rectangle {
                    color: preview.c("color_surface_window_alt")
                    Layout.preferredWidth: appWindow.width * 0.34
                    Layout.fillHeight: true

                    Column {
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 2

                        Text {
                            text: i18n.t("Locais")
                            font.capitalization: Font.AllUppercase
                            color: preview.c("color_text_muted")
                            font.family: preview.uiFamily
                            font.pixelSize: 9
                            font.weight: Font.DemiBold
                            bottomPadding: 4
                        }
                        Repeater {
                            model: [i18n.t("Início"), i18n.t("Documentos"), i18n.t("Downloads"), i18n.t("Imagens")]
                            delegate: Rectangle {
                                id: place
                                required property string modelData
                                required property int index
                                width: parent.width
                                height: 22
                                radius: preview.radiusSmall
                                color: index === 0 ? preview.c("color_selection_background") : "transparent"

                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    x: 8
                                    text: place.modelData
                                    color: place.index === 0 ? preview.c("color_text_on_selection") : preview.c("color_text_primary")
                                    font.family: preview.uiFamily
                                    font.pixelSize: 11
                                }
                            }
                        }
                    }
                }
                // Área de conteúdo.
                Rectangle {
                    color: preview.c("color_surface_view")
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Column {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 6

                        Rectangle {
                            width: parent.width
                            height: 24
                            radius: preview.radiusSmall
                            color: preview.c("color_surface_input")
                            border.color: preview.c("color_border_strong")

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                x: 8
                                text: i18n.t("Buscar…")
                                color: preview.c("color_text_muted")
                                font.family: preview.uiFamily
                                font.pixelSize: 11
                            }
                        }
                        Text {
                            text: i18n.t("Texto principal")
                            color: preview.c("color_text_primary")
                            font.family: preview.uiFamily
                            font.pixelSize: 12
                        }
                        Text {
                            text: i18n.t("Texto secundário")
                            color: preview.c("color_text_secondary")
                            font.family: preview.uiFamily
                            font.pixelSize: 11
                        }
                        Text {
                            text: i18n.t("Desabilitado")
                            color: preview.c("color_text_disabled")
                            font.family: preview.uiFamily
                            font.pixelSize: 11
                        }
                        Text {
                            text: i18n.t("Link")
                            color: preview.c("color_state_link")
                            font.family: preview.uiFamily
                            font.pixelSize: 11
                            font.underline: true
                        }
                        Row {
                            spacing: 6

                            Rectangle {
                                width: 76
                                height: 24
                                radius: preview.radiusMedium
                                color: preview.c("color_accent_base")

                                Text {
                                    anchors.centerIn: parent
                                    text: i18n.t("Confirmar")
                                    color: preview.c("color_text_on_accent")
                                    font.family: preview.uiFamily
                                    font.pixelSize: 11
                                    font.weight: Font.Medium
                                }
                            }
                            Rectangle {
                                width: 76
                                height: 24
                                radius: preview.radiusMedium
                                color: preview.c("color_surface_button")
                                border.color: preview.c("color_border_strong")

                                Text {
                                    anchors.centerIn: parent
                                    text: i18n.t("Cancelar")
                                    color: preview.c("color_text_primary")
                                    font.family: preview.uiFamily
                                    font.pixelSize: 11
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Cartão de widget e dica (shell, translúcidos).
    GlassSurface {
        id: card
        backdrop: backdropBlurred
        x: 18
        y: appWindow.y + appWindow.height + 16
        width: parent.width * 0.55
        height: 96
        radius: preview.radiusLarge
        color: preview.c("color_surface_card")
        surfaceOpacity: preview.alpha.panel
        blur: preview.blur
        borderColor: preview.c("color_border_subtle")

        Column {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 6

            Text {
                text: i18n.t("Sistema")
                color: preview.c("color_text_primary")
                font.family: preview.uiFamily
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }
            Repeater {
                model: [["CPU", 0.32, "color_tint_violet"], [i18n.t("Memória"), 0.58, "color_tint_cyan"]]
                delegate: Column {
                    id: meter
                    required property var modelData
                    width: parent.width
                    spacing: 3

                    Text {
                        text: meter.modelData[0]
                        color: preview.c("color_text_secondary")
                        font.family: preview.uiFamily
                        font.pixelSize: 10
                    }
                    Rectangle {
                        width: parent.width
                        height: 4
                        radius: 2
                        color: preview.c("color_surface_active")

                        Rectangle {
                            width: parent.width * meter.modelData[1]
                            height: parent.height
                            radius: 2
                            color: preview.c(meter.modelData[2])
                        }
                    }
                }
            }
        }
    }
    GlassSurface {
        backdrop: backdropBlurred
        x: card.x + card.width + 12
        y: card.y + 24
        width: parent.width - x - 18
        height: 48
        radius: preview.radiusMedium
        color: preview.c("color_surface_tooltip")
        surfaceOpacity: preview.alpha.tooltip
        blur: preview.blur
        borderColor: preview.c("color_border_subtle")

        Text {
            anchors.fill: parent
            anchors.margins: 10
            text: i18n.t("Dica: texto do tema sobre a dica")
            color: preview.c("color_text_primary")
            font.family: preview.uiFamily
            font.pixelSize: 11
            wrapMode: Text.Wrap
        }
    }

    // Dock com cartões tingidos.
    GlassSurface {
        backdrop: backdropBlurred
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14
        width: dockRow.implicitWidth + 16
        height: 52
        radius: preview.radiusLarge
        color: preview.c("color_surface_panel")
        surfaceOpacity: preview.alpha.panel
        blur: preview.blur
        borderColor: preview.c("color_border_subtle")

        Row {
            id: dockRow
            anchors.centerIn: parent
            spacing: 8

            Repeater {
                model: ["color_tint_violet", "color_tint_blue", "color_tint_orange", "color_tint_green", "color_tint_pink"]
                delegate: Rectangle {
                    required property string modelData
                    required property int index
                    width: 36
                    height: 36
                    radius: preview.radiusMedium
                    color: Qt.tint(preview.c("color_surface_card_raised"), Qt.alpha(preview.c(modelData), 0.25))
                    border.color: Qt.tint(preview.c("color_border_strong"), Qt.alpha(preview.c(modelData), 0.3))

                    Rectangle {
                        anchors.centerIn: parent
                        width: 16
                        height: 16
                        radius: 4
                        color: preview.c(parent.modelData)
                    }
                    Rectangle {
                        visible: parent.index < 2
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.top: parent.bottom
                        anchors.topMargin: 3
                        width: parent.index === 0 ? 10 : 4
                        height: 3
                        radius: 1.5
                        color: parent.index === 0 ? preview.c("color_accent_base") : preview.c("color_text_muted")
                    }
                }
            }
        }
    }
}
