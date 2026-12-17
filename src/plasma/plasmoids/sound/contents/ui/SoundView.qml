pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Sound.js" as Sound
import "Strings.js" as S

// Popup do som: volume da saída, a lista de saídas de áudio e o volume do microfone.
// Não conhece o PulseAudio: recebe níveis de 0 a 1 e um modelo de saídas com os papéis `Name` e
// `Description` (os do Plasma), e avisa por sinais o que mudar. Assim roda fora da sessão nos testes.
ColumnLayout {
    id: view

    property bool hasOutput: false
    property real outputLevel: 0
    property bool outputMuted: false
    property var outputs: null
    // `Name` da saída em uso.
    property string currentOutput: ""
    property bool hasInput: false
    property real inputLevel: 0
    property bool inputMuted: false

    signal outputMoved(real value)
    signal outputMuteToggled()
    // `device`: o objeto da saída no Plasma (papel PulseObject), ou null fora dele.
    signal outputChosen(var device, int row)
    signal inputMoved(real value)
    signal inputMuteToggled()
    signal settingsRequested()

    readonly property Style style: Style {}

    spacing: style.gapTight

    CardHeader {
        glyph: Sound.glyphFor(view.outputLevel, view.outputMuted || !view.hasOutput)
        title: S.t("Som")
        detail: !view.hasOutput ? S.t("Nenhuma saída") : view.outputMuted ? S.t("Sem som") : ""
        Layout.fillWidth: true
        Layout.bottomMargin: view.style.gapTight
    }

    Text {
        text: S.t("Saída")
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
        font.weight: Font.DemiBold
    }
    LevelSlider {
        objectName: "output"
        title: S.t("Volume")
        enabled: view.hasOutput
        value: view.outputLevel
        glyph: Sound.glyphFor(view.outputLevel, view.outputMuted)
        dimmed: view.outputMuted || !view.hasOutput
        onMoved: function (value) {
            view.outputMoved(value);
        }
        onGlyphClicked: view.outputMuteToggled()
        Layout.fillWidth: true
    }
    Repeater {
        model: view.outputs
        delegate: ChoiceRow {
            required property int index
            required property var model
            objectName: "output" + index
            glyph: "volume"
            label: model.Description ?? ""
            checked: (model.Name ?? "") === view.currentOutput
            onActivated: view.outputChosen(model.PulseObject ?? null, index)
            Layout.fillWidth: true
        }
    }

    Text {
        visible: view.hasInput
        text: S.t("Entrada")
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
        font.weight: Font.DemiBold
        Layout.topMargin: view.style.gapTight
    }
    LevelSlider {
        objectName: "input"
        title: S.t("Microfone")
        visible: view.hasInput
        value: view.inputLevel
        glyph: view.inputMuted ? "mic-off" : "mic"
        dimmed: view.inputMuted
        onMoved: function (value) {
            view.inputMoved(value);
        }
        onGlyphClicked: view.inputMuteToggled()
        Layout.fillWidth: true
    }

    Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        Layout.topMargin: view.style.gapTight
        Layout.bottomMargin: view.style.gapTight
    }
    MenuRow {
        glyph: "gear"
        label: S.t("Configurações de som…")
        onActivated: view.settingsRequested()
        Layout.fillWidth: true
    }
}
