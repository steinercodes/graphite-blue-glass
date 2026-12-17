// Bluetooth (ADR 0020, etapa 4): ligar e desligar e os aparelhos pareados, pelas fontes e regras
// das configurações rápidas da barra (SystemState). Parear um aparelho novo fica no módulo do KDE.
import QtQuick
import QtQuick.Layouts
import org.kde.kitemmodels as KItemModels

SystemPage {
    id: root
    required property var system
    readonly property var bt: system ? system.bt : null

    title: i18n.t("Bluetooth")
    description: i18n.t("Fones, teclados e outros aparelhos sem fio.")
    modules: ["kcm_bluetooth"]
    available: bt !== null && bt.available
    unavailableText: bt === null ? i18n.t("O Bluetooth precisa do módulo do Plasma para o BlueZ (bluez-qt).")
                                 : i18n.t("Nenhum adaptador Bluetooth encontrado.")

    Card {
        ui: root.ui
        Layout.fillWidth: true

        ThemedSwitch {
            ui: root.ui
            text: i18n.t("Bluetooth")
            checked: root.bt !== null && root.bt.operational
            Layout.fillWidth: true
            onToggled: root.system.setBluetooth(checked)
        }
    }
    Card {
        ui: root.ui
        visible: root.bt !== null && root.bt.operational
        title: i18n.t("Aparelhos pareados")
        Layout.fillWidth: true

        // Só os pareados, como na barra.
        KItemModels.KSortFilterProxyModel {
            id: paired
            sourceModel: root.bt ? root.bt.devices : null
            filterRoleName: "Paired"
            filterString: "true"
        }
        Repeater {
            id: devices
            model: root.bt ? paired : null
            delegate: ChoiceItem {
                required property var model
                ui: root.ui
                glyph: "bluetooth"
                text: model.Name ?? ""
                detail: model.Connected === true ? i18n.t("Conectado") : i18n.t("Desconectado")
                checked: model.Connected === true
                Layout.fillWidth: true
                onClicked: root.bt.toggleDevice(model.Device ?? null)
            }
        }
        Text {
            visible: devices.count === 0
            text: i18n.t("Nenhum aparelho pareado. Para parear um novo, abra o módulo do KDE abaixo.")
            color: root.ui.color("color.text.muted")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
    }
}
