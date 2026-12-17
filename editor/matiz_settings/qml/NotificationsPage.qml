// Notificações (ADR 0020, etapa 4): o Não perturbe, pela mesma regra das configurações rápidas da
// barra (SystemState), e o módulo do KDE dentro da página, com as regras de cada aplicativo.
import QtQuick
import QtQuick.Layouts

SystemPage {
    id: root
    required property var system

    title: i18n.t("Notificações")
    description: i18n.t("Não perturbe e os avisos de cada aplicativo.")
    embedded: "plasma/kcms/systemsettings/kcm_notifications"
    available: system !== null

    Card {
        ui: root.ui
        Layout.fillWidth: true

        ThemedSwitch {
            ui: root.ui
            text: i18n.t("Não perturbe")
            checked: root.system !== null && root.system.dnd
            Layout.fillWidth: true
            onToggled: root.system.toggleDnd()
        }
        FieldLabel {
            ui: root.ui
            hint: i18n.t("Esconde os avisos até ser desligado; desligar também encerra o pedido de silêncio dos aplicativos (vídeo, jogo).")
            Layout.fillWidth: true
        }
    }
}
