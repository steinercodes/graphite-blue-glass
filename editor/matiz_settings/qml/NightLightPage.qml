// Luz noturna (ADR 0020, etapa 4): o estado agora, pelo KWin (SystemState), e o módulo do KDE
// dentro da página, onde ela se liga, se agenda e muda de temperatura. A pausa rápida fica na
// barra: o KWin solta a pausa quando o programa que a pediu fecha, e a do app acabaria com a janela.
import QtQuick
import QtQuick.Layouts

SystemPage {
    id: root
    required property var system
    readonly property var night: system ? system.night : ({})
    readonly property string state: system ? system.nightState : "unavailable"

    title: i18n.t("Luz noturna")
    description: i18n.t("Cores mais quentes à noite, para cansar menos a vista.")
    embedded: state === "unavailable" ? "" : "plasma/kcms/systemsettings/kcm_nightlight"
    available: system !== null && state !== "unavailable"
    unavailableText: i18n.t("A Luz noturna não está disponível nesta sessão (precisa do KWin no Wayland).")

    Card {
        ui: root.ui
        title: root.state === "on" ? i18n.t("Ligada") : root.state === "paused" ? i18n.t("Pausada") : i18n.t("Desligada")
        description: root.state === "off" ? i18n.t("Ligue e agende abaixo.")
                   : i18n.t("Temperatura agora: %1 K").arg(Number(root.night.currentTemperature ?? 0))
        Layout.fillWidth: true
    }
}
