// Tela e brilho (ADR 0020, etapa 4): o brilho de cada tela, pela fonte de brilho das
// configurações rápidas da barra (o PowerDevil, em SystemState). Resolução, escala, posição e as
// demais opções das telas ficam no módulo do KDE.
import QtQuick
import QtQuick.Layouts

SystemPage {
    id: root
    required property var system
    readonly property var screens: system ? system.screens : null

    title: i18n.t("Tela e brilho")
    description: i18n.t("Brilho das telas; resolução, escala e posição no módulo do KDE.")
    modules: ["kcm_kscreen", "kcm_nightlight"]

    Card {
        ui: root.ui
        title: i18n.t("Brilho")
        Layout.fillWidth: true

        Repeater {
            id: displays
            model: root.screens ? root.screens.displays : null
            delegate: ColumnLayout {
                id: display
                required property var model
                readonly property int maximum: model.maxBrightness ?? 0
                spacing: 2
                Layout.fillWidth: true

                FieldLabel {
                    ui: root.ui
                    text: display.model.label ?? ""
                    Layout.fillWidth: true
                }
                LevelRow {
                    ui: root.ui
                    glyph: "sun"
                    label: i18n.t("Brilho de %1").arg(display.model.label ?? "")
                    value: display.maximum > 0 ? display.model.brightness / display.maximum : 0
                    Layout.fillWidth: true
                    // Nunca zero, como na barra: uma tela apagada não teria como voltar por ela.
                    onMoved: value => {
                        if (display.maximum > 0)
                            root.screens.setBrightness(display.model.displayName ?? "",
                                                       Math.max(1, Math.round(value * display.maximum)));
                    }
                }
            }
        }
        Text {
            visible: displays.count === 0
            text: root.screens === null ? i18n.t("O brilho precisa do PowerDevil, o serviço de energia do Plasma.")
                                        : i18n.t("Nenhuma tela com brilho ajustável (monitores externos precisam de DDC/CI).")
            color: root.ui.color("color.text.muted")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
    }
}
