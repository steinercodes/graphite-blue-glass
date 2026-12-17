// Som (ADR 0020, etapa 4): volume, mudo e saída em uso, "volume acima de 100%" e o microfone,
// pelas fontes e regras das configurações rápidas da barra (SystemState).
import QtQuick
import QtQuick.Layouts

SystemPage {
    id: root
    required property var system
    readonly property var sound: system ? system.sound : null

    title: i18n.t("Som")
    description: i18n.t("Volume, saída de som e microfone.")
    modules: ["kcm_pulseaudio"]
    available: sound !== null
    unavailableText: i18n.t("O som precisa do módulo do Plasma para o PulseAudio (plasma-pa).")

    Card {
        ui: root.ui
        title: i18n.t("Saída")
        Layout.fillWidth: true

        LevelRow {
            ui: root.ui
            glyph: root.system && root.system.sink && !root.system.sink.muted ? "volume-high" : "volume-off"
            label: i18n.t("Volume")
            muteLabel: i18n.t("Sem som")
            value: root.system ? root.system.level : 0
            maximum: root.system ? root.system.maxLevel : 1
            canMute: root.system !== null && root.system.sink !== null
            muted: root.system === null || root.system.sink === null || root.system.sink.muted
            enabled: canMute
            Layout.fillWidth: true
            onMoved: value => root.system.setLevel(root.system.sink, value, root.system.maxLevel)
            onMuteToggled: root.system.toggleMute(root.system.sink)
        }
        ThemedSwitch {
            ui: root.ui
            text: i18n.t("Volume acima de 100%")
            checked: root.sound !== null && root.sound.overAmplify
            Layout.fillWidth: true
            onToggled: root.sound.setOverAmplify(checked)
        }
        FieldLabel {
            ui: root.ui
            text: i18n.t("Tocar em")
            Layout.fillWidth: true
        }
        Repeater {
            model: root.sound ? root.sound.sinks : null
            delegate: ChoiceItem {
                required property var model
                ui: root.ui
                glyph: "volume-high"
                text: model.Description ?? ""
                checked: root.system !== null && root.system.sink !== null && (model.Name ?? "") === root.system.sink.name
                Layout.fillWidth: true
                onClicked: {
                    const device = model.PulseObject ?? null;
                    if (device)
                        device.default = true;
                }
            }
        }
    }
    Card {
        ui: root.ui
        title: i18n.t("Entrada")
        Layout.fillWidth: true

        LevelRow {
            ui: root.ui
            visible: root.system !== null && root.system.mic !== null
            glyph: root.system && root.system.mic && !root.system.mic.muted ? "mic" : "mic-off"
            label: i18n.t("Volume do microfone")
            muteLabel: i18n.t("Microfone desligado")
            value: root.system ? root.system.micLevel : 0
            canMute: true
            muted: root.system === null || root.system.mic === null || root.system.mic.muted
            Layout.fillWidth: true
            onMoved: value => root.system.setLevel(root.system.mic, value, 1)
            onMuteToggled: root.system.toggleMute(root.system.mic)
        }
        Text {
            visible: root.system === null || root.system.mic === null
            text: i18n.t("Nenhum microfone encontrado.")
            color: root.ui.color("color.text.muted")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
        }
    }
}
