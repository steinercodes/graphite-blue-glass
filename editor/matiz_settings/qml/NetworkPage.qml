// Rede (ADR 0020, etapa 4): rede, Wi-Fi e modo avião, e as conexões para ligar e desligar, pelas
// fontes e regras das configurações rápidas da barra (SystemState). Uma Wi-Fi nova pede a senha
// pela janela do Plasma; editar conexões fica no módulo do KDE (em Qt Widgets: abre na janela dele).
import QtQuick
import QtQuick.Layouts
import "quicksettings/Connection.js" as Net

SystemPage {
    id: root
    required property var system
    readonly property var net: system ? system.net : null

    title: i18n.t("Rede")
    description: i18n.t("Conexões com fio e Wi-Fi.")
    modules: ["kcm_networkmanagement"]
    available: net !== null
    unavailableText: i18n.t("A rede precisa do módulo do Plasma para o NetworkManager (plasma-nm).")

    // Com a página aberta, uma busca nova de redes de tempos em tempos, como na barra.
    Timer {
        interval: 15000
        repeat: true
        triggeredOnStart: true
        running: root.net !== null && root.visible
        onTriggered: root.net.scan()
    }
    Card {
        ui: root.ui
        title: root.net && root.net.activeName !== "" ? root.net.activeName : i18n.t("Desconectado")
        description: root.net && root.net.connecting ? i18n.t("Conectando…")
                   : root.net && root.net.activeName !== "" ? i18n.t("Conectado") : ""
        Layout.fillWidth: true

        ThemedSwitch {
            ui: root.ui
            text: i18n.t("Rede")
            checked: root.net !== null && root.net.networkingEnabled
            Layout.fillWidth: true
            onToggled: root.net.setNetworking(checked)
        }
        ThemedSwitch {
            ui: root.ui
            visible: root.net !== null && root.net.wirelessAvailable
            enabled: root.net !== null && root.net.networkingEnabled
            text: i18n.t("Wi-Fi")
            checked: root.net !== null && root.net.wirelessEnabled
            Layout.fillWidth: true
            onToggled: root.system.setWireless(checked)
        }
        ThemedSwitch {
            ui: root.ui
            visible: root.net !== null && (root.net.wirelessAvailable || (root.system.bt !== null && root.system.bt.available))
            text: i18n.t("Modo avião")
            checked: root.net !== null && root.net.airplane
            Layout.fillWidth: true
            onToggled: root.net.setAirplane(checked)
        }
    }
    Card {
        ui: root.ui
        title: i18n.t("Conexões")
        Layout.fillWidth: true

        Repeater {
            id: connections
            model: root.net ? root.net.connections : null
            delegate: ChoiceItem {
                id: item
                required property var model
                readonly property int connectionState: model.ConnectionState ?? 0
                ui: root.ui
                glyph: Net.glyphForType(model.Type ?? 0)
                text: model.Name ?? ""
                detail: connectionState === Net.ACTIVATING ? i18n.t("Conectando…") : (model.Section ?? "")
                checked: connectionState === Net.ACTIVATED
                Layout.fillWidth: true
                onClicked: root.net.toggle(item.model)
            }
        }
        Text {
            visible: connections.count === 0
            text: i18n.t("Nenhuma conexão disponível.")
            color: root.ui.color("color.text.muted")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
        }
    }
}
