// Energia (ADR 0020, etapa 4): o perfil de energia (power-profiles-daemon) e a bateria (UPower),
// como nas configurações rápidas da barra (SystemState). Suspensão, tela e botões ficam no módulo
// do KDE.
import QtQuick
import QtQuick.Layouts

SystemPage {
    id: root
    required property var system
    readonly property var names: ({
        "power-saver": i18n.t("Economia"),
        "balanced": i18n.t("Equilibrado"),
        "performance": i18n.t("Desempenho")
    })

    title: i18n.t("Energia")
    description: i18n.t("Perfil de energia e bateria; suspensão e tela no módulo do KDE.")
    modules: ["kcm_powerdevilprofilesconfig"]

    Card {
        ui: root.ui
        visible: root.system !== null && root.system.hasBattery
        title: i18n.t("Bateria")
        description: root.system === null ? ""
                   : (root.system.batteryCharging ? i18n.t("%1%, carregando") : i18n.t("%1%")).arg(root.system.batteryPercent)
        Layout.fillWidth: true
    }
    Card {
        ui: root.ui
        title: i18n.t("Perfil de energia")
        description: root.system !== null && root.system.profiles.length > 1
            ? i18n.t("Economia gasta menos e esquenta menos; Desempenho deixa tudo mais rápido.")
            : i18n.t("O perfil de energia precisa do power-profiles-daemon, que não respondeu.")
        Layout.fillWidth: true

        Segmented {
            ui: root.ui
            visible: root.system !== null && root.system.profiles.length > 1
            options: root.system ? root.system.profiles.map(p => ({ value: p, text: root.names[p] ?? p })) : []
            value: root.system ? root.system.activeProfile : ""
            Layout.fillWidth: true
            onChosen: value => root.system.chooseProfile(value)
        }
    }
}
