pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.private.volume as Vol
import "Sound.js" as Sound
import "Strings.js" as S

// Som pelo módulo do Plasma para o PulseAudio e o PipeWire (privado; o mesmo do ícone de som
// padrão, verificado no Plasma 6.8.4). Clique abre o popup; a roda muda o volume de 5 em 5%;
// o botão do meio liga e desliga o mudo.
PlasmoidItem {
    id: root

    // Aqui o volume não sobe além de 100% (Sound.NORMAL_VOLUME).
    readonly property var sink: Vol.PreferredDevice.sink
    readonly property var source: Vol.PreferredDevice.source
    // O nível de verdade, mesmo acima de 100% (posto por outro programa).
    readonly property real level: sink ? sink.volume / Sound.NORMAL_VOLUME : 0
    readonly property bool muted: !sink || sink.muted

    preferredRepresentation: compactRepresentation
    toolTipMainText: S.t("Som")
    toolTipSubText: !sink ? S.t("Nenhuma saída") : sink.muted ? S.t("Sem som")
        : S.t("Volume: %1%").arg(Math.round(level * 100))

    Vol.SinkModel {
        id: sinks
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    // Nível de 0 a 1; subir o volume tira o mudo, como nos outros sistemas.
    function setLevel(device, value) {
        if (!device || !device.volumeWritable) {
            return;
        }
        // Até 100%, ou abaixando um volume que já estava acima disso (posto por outro programa).
        const level = Math.max(0, Math.min(Math.max(1, device.volume / Sound.NORMAL_VOLUME), value));
        device.volume = Math.round(level * Sound.NORMAL_VOLUME);
        if (device.muted && level > 0) {
            device.muted = false;
        }
    }
    function toggleMute(device) {
        if (device) {
            device.muted = !device.muted;
        }
    }

    compactRepresentation: BarButton {
        glyph: Sound.glyphFor(root.level, root.muted)
        dimmed: root.muted
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        onMiddleClicked: root.toggleMute(root.sink)
        onStepped: function (steps) {
            const next = Sound.stepLevel(root.level, steps * 0.05, 1);
            if (next >= 0) {
                root.setLevel(root.sink, next);
            }
        }
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
    }
    fullRepresentation: SoundView {
        hasOutput: root.sink !== null
        outputLevel: root.level
        outputMuted: root.muted
        outputs: sinks
        currentOutput: root.sink ? root.sink.name : ""
        hasInput: root.source !== null
        inputLevel: root.source ? root.source.volume / Sound.NORMAL_VOLUME : 0
        inputMuted: !root.source || root.source.muted
        onOutputMoved: function (value) {
            root.setLevel(root.sink, value);
        }
        onOutputMuteToggled: root.toggleMute(root.sink)
        onOutputChosen: function (device) {
            if (device) {
                device.default = true;
            }
        }
        onInputMoved: function (value) {
            root.setLevel(root.source, value);
        }
        onInputMuteToggled: root.toggleMute(root.source)
        onSettingsRequested: {
            root.expanded = false;
            launcher.connectSource("kstart -- systemsettings kcm_pulseaudio");
        }
        Layout.preferredWidth: 300
        Layout.preferredHeight: implicitHeight
    }
}
