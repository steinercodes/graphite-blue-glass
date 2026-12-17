pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kitemmodels as KItemModels
import "Control.js" as Control
import "Connection.js" as Net
import "Sound.js" as Sound
import "Strings.js" as S

// Popup das configurações rápidas, como o menu do sistema do GNOME: em cima, a bateria e os botões
// de captura de tela, configurações, bloqueio e energia; depois, o volume (com as saídas e o
// microfone) e o brilho; os botões em pílula (rede, Bluetooth, modo de energia, Luz noturna, Não
// perturbe, modo avião), cada um com a sua lista embaixo; e a mídia tocando.
// Não conhece o Plasma: recebe estados e modelos com os papéis do Plasma e avisa por sinais o que
// mudar. Assim roda fora da sessão nos testes.
ColumnLayout {
    id: view

    property bool hasBattery: false
    property int batteryPercent: 0
    property bool batteryCharging: false
    property bool canLock: true
    property bool canSuspend: false
    property bool canReboot: false
    property bool canShutdown: false
    property bool canLogout: false

    property bool hasSound: false
    property real soundLevel: 0
    // Fim do volume: 1 (100%) ou mais, com "Volume acima de 100%" ligado.
    property real soundMaximum: 1
    property bool overAmplify: false
    property bool soundMuted: false
    property var outputs: null
    // `Name` da saída em uso.
    property string currentOutput: ""
    property bool hasInput: false
    property real inputLevel: 0
    property bool inputMuted: false
    property var displays: null

    // Rede (NetworkSource): sem ela, o botão não aparece.
    property bool hasNetwork: false
    property string networkGlyph: "ethernet"
    property bool networkConnected: false
    property bool networkConnecting: false
    property string networkName: ""
    property int networkType: 0
    property bool networkingEnabled: true
    property bool wirelessAvailable: false
    property bool wirelessEnabled: false
    property var connections: null
    property bool hasBluetooth: false
    property bool bluetoothEnabled: false
    property int bluetoothConnected: 0
    property string bluetoothName: ""
    property var bluetoothDevices: null
    property bool airplaneAvailable: false
    property bool airplane: false
    property var profiles: []
    property string activeProfile: ""
    // "unavailable", "off", "paused" ou "on" (Control.nightState).
    property string nightState: "unavailable"
    property bool dndActive: false

    property bool hasMedia: false
    property string mediaTitle: ""
    property string mediaArtist: ""
    property bool mediaPlaying: false
    property bool canPrevious: false
    property bool canNext: false
    property bool canPlay: true
    property bool canPause: true
    function mediaButton(action) {
        if (action === "previous") {
            return { glyph: "prev", enabled: view.canPrevious, name: S.t("Faixa anterior") };
        }
        if (action === "next") {
            return { glyph: "next", enabled: view.canNext, name: S.t("Próxima faixa") };
        }
        return view.mediaPlaying ? { glyph: "pause", enabled: view.canPause, name: S.t("Pausar") }
                                 : { glyph: "play", enabled: view.canPlay, name: S.t("Tocar") };
    }

    // A lista aberta: "power", "sound", "network", "bluetooth", "energy" ou "" (nenhuma).
    property string menu: ""

    signal soundMoved(real value)
    signal soundMuteToggled()
    signal overAmplifyToggled(bool on)
    // `device`: o objeto da saída no Plasma (papel PulseObject), ou null fora dele.
    signal outputChosen(var device, int row)
    signal inputMoved(real value)
    signal inputMuteToggled()
    // O brilho absoluto da tela (de 1 ao máximo dela): nunca zero, que num notebook apaga a luz.
    signal brightnessSet(string displayName, int value)
    signal networkToggled()
    signal wirelessToggled(bool enable)
    // A linha inteira do modelo (o delegate), para quem liga saber caminho e aparelho.
    signal connectionToggled(var connection)
    signal networkMenuOpened()
    signal bluetoothToggled()
    signal deviceToggled(var device)
    signal airplaneToggled()
    signal profileChosen(string profile)
    signal nightToggled()
    signal dndToggled()
    signal mediaPlayPause()
    signal mediaPrevious()
    signal mediaNext()
    signal screenshotRequested()
    // "" abre as Configurações do Sistema; senão, o módulo (kcm_networkmanagement, por exemplo).
    signal settingsRequested(string module)
    // "lock", "suspend", "reboot", "shutdown" ou "logout".
    signal sessionRequested(string action)

    readonly property Style style: Style {}
    readonly property string nextProfile: Control.nextProfile(profiles, activeProfile)
    readonly property var profileNames: ({
        "power-saver": S.t("Economia"),
        "balanced": S.t("Equilibrado"),
        "performance": S.t("Desempenho")
    })
    readonly property var nightTexts: ({
        "unavailable": S.t("Indisponível"),
        "off": S.t("Desligada"),
        "paused": S.t("Pausada"),
        "on": S.t("Ligada")
    })
    readonly property string networkTitle: networkType === Net.WIRELESS || networkGlyph.indexOf("wifi") === 0
        ? S.t("Wi-Fi") : networkGlyph.indexOf("ethernet") === 0 ? S.t("Cabeada") : S.t("Rede")
    readonly property string networkDetail: !networkingEnabled ? S.t("Desligada")
        : networkConnecting ? S.t("Conectando…")
        : networkConnected ? (networkName.length > 0 ? networkName : S.t("Conectado"))
        : S.t("Desconectado")
    // Com placa Wi-Fi, o botão de rede é o do Wi-Fi (o clique liga e desliga o Wi-Fi, e é isso que
    // ele mostra); sem ela, é o da rede cabeada (o clique liga e desliga a rede).
    readonly property string networkTileTitle: wirelessAvailable ? S.t("Wi-Fi") : networkTitle
    readonly property string networkTileDetail: !wirelessAvailable ? networkDetail
        : !networkingEnabled ? S.t("Desligada")
        : !wirelessEnabled ? S.t("Desligado")
        : networkConnecting ? S.t("Conectando…")
        : networkConnected && networkType === Net.WIRELESS ? (networkName.length > 0 ? networkName : S.t("Conectado"))
        : S.t("Ligado")
    // Aceso é o que o clique desliga: o Wi-Fi, com placa; sem ela, a rede toda.
    readonly property bool networkTileChecked: wirelessAvailable ? networkingEnabled && wirelessEnabled : networkingEnabled
    readonly property bool hasEnergy: nextProfile.length > 0
    // Quais botões existem, na ordem. Só muda quando um aparece ou some (os valores são booleanos,
    // que só avisam quando mudam): o estado de cada um vem de tileOf, e assim um botão (e a lista
    // aberta embaixo dele) não é refeito a cada mudança, o que perderia a rolagem e o foco.
    readonly property var tileKeys: {
        const keys = [];
        if (view.hasNetwork) {
            keys.push("network");
        }
        if (view.hasBluetooth) {
            keys.push("bluetooth");
        }
        if (view.hasEnergy) {
            keys.push("energy");
        }
        keys.push("night", "dnd");
        if (view.airplaneAvailable) {
            keys.push("airplane");
        }
        return keys;
    }

    // O estado do botão `key`: glifo, título, detalhe, ligado e se tem lista.
    function tileOf(key) {
        if (key === "network") {
            return { glyph: view.networkGlyph, title: view.networkTileTitle, subtitle: view.networkTileDetail,
                     checked: view.networkTileChecked, menu: true };
        }
        if (key === "bluetooth") {
            return { glyph: "bluetooth", title: S.t("Bluetooth"),
                     subtitle: !view.bluetoothEnabled ? S.t("Desligado")
                         : view.bluetoothConnected > 1 ? S.t("%1 aparelhos").arg(view.bluetoothConnected)
                         : view.bluetoothConnected === 1 ? view.bluetoothName : S.t("Ligado"),
                     checked: view.bluetoothEnabled, menu: true };
        }
        if (key === "energy") {
            return { glyph: Control.profileGlyph(view.activeProfile), title: S.t("Energia"),
                     subtitle: view.profileNames[view.activeProfile] ?? view.activeProfile,
                     checked: view.activeProfile !== "balanced", menu: true };
        }
        if (key === "night") {
            return { glyph: "moon", title: S.t("Luz noturna"), subtitle: view.nightTexts[view.nightState] ?? "",
                     checked: view.nightState === "on", menu: false };
        }
        if (key === "dnd") {
            return { glyph: view.dndActive ? "bell-off" : "bell", title: S.t("Não perturbe"),
                     subtitle: view.dndActive ? S.t("Ligado") : S.t("Desligado"), checked: view.dndActive, menu: false };
        }
        return { glyph: "airplane", title: S.t("Modo avião"), subtitle: view.airplane ? S.t("Ligado") : S.t("Desligado"),
                 checked: view.airplane, menu: false };
    }

    spacing: style.gapWide

    function toggleMenu(key) {
        view.menu = view.menu === key ? "" : key;
        if (view.menu === "network") {
            view.networkMenuOpened();
        }
    }
    function pressTile(key) {
        if (key === "network") {
            view.networkToggled();
        } else if (key === "bluetooth") {
            view.bluetoothToggled();
        } else if (key === "energy") {
            view.profileChosen(view.nextProfile);
        } else if (key === "night") {
            view.nightToggled();
        } else if (key === "dnd") {
            view.dndToggled();
        } else if (key === "airplane") {
            view.airplaneToggled();
        }
    }

    // Botão redondo da linha de cima (captura, configurações, bloqueio, energia).
    component RoundButton: Rectangle {
        id: round

        property string glyph: ""
        property string tip: ""
        property bool checked: false
        signal clicked()

        implicitWidth: 36
        implicitHeight: 36
        radius: 18
        color: checked ? view.style.active : roundMouse.containsMouse || activeFocus ? view.style.active : view.style.input
        border.color: activeFocus ? view.style.accent : view.style.borderSubtle
        border.width: activeFocus ? 2 : 1
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: tip
        Keys.onReturnPressed: round.clicked()
        Keys.onSpacePressed: round.clicked()

        Glyph {
            anchors.centerIn: parent
            width: 16
            height: 16
            name: round.glyph
            color: view.style.text
        }
        MouseArea {
            id: roundMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: round.clicked()
        }
    }
    // Lista que abre embaixo de um botão: cabeçalho com o glifo num círculo e o conteúdo.
    component MenuCard: Rectangle {
        id: card

        property string glyph: ""
        property string title: ""
        default property alias content: body.data

        radius: view.style.radiusLarge
        color: view.style.card
        border.color: view.style.borderSubtle
        border.width: 1
        implicitHeight: body.implicitHeight + 2 * view.style.gap

        ColumnLayout {
            id: body
            x: view.style.gap
            y: view.style.gap
            width: card.width - 2 * view.style.gap
            spacing: view.style.gapTight

            RowLayout {
                spacing: view.style.gap
                Layout.fillWidth: true
                Layout.bottomMargin: view.style.gapTight

                Rectangle {
                    Layout.preferredWidth: 28
                    Layout.preferredHeight: 28
                    radius: 14
                    color: view.style.accent

                    Glyph {
                        anchors.centerIn: parent
                        width: 15
                        height: 15
                        name: card.glyph
                        color: view.style.textOnAccent
                    }
                }
                Text {
                    text: card.title
                    color: view.style.text
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.uiSize + 1
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }
        }
    }
    component Separator: Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
    }

    // Bateria e os botões redondos.
    RowLayout {
        spacing: view.style.gap
        Layout.fillWidth: true

        RowLayout {
            objectName: "battery"
            visible: view.hasBattery
            spacing: view.style.gapTight

            Glyph {
                name: view.batteryCharging ? "bolt" : "battery"
                color: view.style.textSecondary
                Layout.preferredWidth: 16
                Layout.preferredHeight: 16
            }
            Text {
                text: view.batteryPercent + "%"
                color: view.style.text
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
                font.features: { "tnum": 1 }
            }
        }
        Item {
            Layout.fillWidth: true
        }
        RoundButton {
            objectName: "screenshot"
            glyph: "camera"
            tip: S.t("Captura de tela")
            onClicked: view.screenshotRequested()
        }
        RoundButton {
            objectName: "settings"
            glyph: "gear"
            tip: S.t("Configurações do Sistema")
            onClicked: view.settingsRequested("")
        }
        RoundButton {
            objectName: "lock"
            visible: view.canLock
            glyph: "lock"
            tip: S.t("Bloquear")
            onClicked: view.sessionRequested("lock")
        }
        RoundButton {
            objectName: "power"
            glyph: "power"
            tip: S.t("Desligar ou sair")
            checked: view.menu === "power"
            onClicked: view.toggleMenu("power")
        }
    }
    MenuCard {
        objectName: "powerMenu"
        visible: view.menu === "power"
        glyph: "power"
        title: S.t("Desligar")
        Layout.fillWidth: true

        Repeater {
            model: [
                { action: "suspend", glyph: "moon", label: S.t("Suspender"), shown: view.canSuspend },
                { action: "reboot", glyph: "restart", label: S.t("Reiniciar…"), shown: view.canReboot },
                { action: "shutdown", glyph: "power", label: S.t("Desligar…"), shown: view.canShutdown },
                { action: "logout", glyph: "logout", label: S.t("Sair…"), shown: view.canLogout }
            ]
            delegate: MenuRow {
                required property var modelData
                objectName: "session-" + modelData.action
                visible: modelData.shown
                glyph: modelData.glyph
                label: modelData.label
                onActivated: view.sessionRequested(modelData.action)
                Layout.fillWidth: true
            }
        }
    }

    // Volume: a seta abre as saídas e o microfone.
    RowLayout {
        visible: view.hasSound
        spacing: view.style.gapTight
        Layout.fillWidth: true

        LevelSlider {
            objectName: "sound"
            title: S.t("Volume")
            value: view.soundLevel
            maximum: view.soundMaximum
            glyph: Sound.glyphFor(view.soundLevel, view.soundMuted)
            dimmed: view.soundMuted
            onMoved: function (value) {
                view.soundMoved(value);
            }
            onGlyphClicked: view.soundMuteToggled()
            Layout.fillWidth: true
        }
        RoundButton {
            objectName: "soundMenuButton"
            glyph: view.menu === "sound" ? "chev-down" : "chev-right"
            tip: S.t("Saídas de som")
            checked: view.menu === "sound"
            implicitWidth: 28
            implicitHeight: 28
            onClicked: view.toggleMenu("sound")
        }
    }
    MenuCard {
        objectName: "soundMenu"
        visible: view.menu === "sound" && view.hasSound
        glyph: "volume-high"
        title: S.t("Saída de som")
        Layout.fillWidth: true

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
        // A opção do sistema (a mesma do Plasma): deixa o volume ir além de 100%, até 150%.
        ChoiceRow {
            objectName: "overAmplify"
            glyph: "volume-high"
            label: S.t("Volume acima de 100%")
            onActivated: view.overAmplifyToggled(!view.overAmplify)
            Layout.fillWidth: true

            SwitchPill {
                anchors.right: parent.right
                anchors.rightMargin: view.style.gap
                anchors.verticalCenter: parent.verticalCenter
                checked: view.overAmplify
            }
        }
        Text {
            visible: view.hasInput
            text: S.t("Microfone")
            color: view.style.textMuted
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            font.weight: Font.DemiBold
            Layout.topMargin: view.style.gapTight
            Layout.leftMargin: view.style.gapTight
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
        Separator {}
        MenuRow {
            glyph: "gear"
            label: S.t("Configurações de som…")
            onActivated: view.settingsRequested("kcm_pulseaudio")
            Layout.fillWidth: true
        }
    }

    // Brilho de cada tela; com mais de uma, o nome de cada uma acima (a contagem é a da própria
    // fila, que avisa quando uma tela entra: a do modelo do Plasma não avisa).
    Repeater {
        id: screens
        model: view.displays
        delegate: ColumnLayout {
            id: display
            required property var model
            spacing: 0
            Layout.fillWidth: true

            Text {
                text: display.model.label ?? ""
                textFormat: Text.PlainText
                visible: screens.count > 1
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            LevelSlider {
                objectName: "brightness-" + (display.model.displayName ?? "")
                value: (display.model.maxBrightness ?? 0) > 0 ? display.model.brightness / display.model.maxBrightness : 0
                title: S.t("Brilho")
                glyph: "sun"
                glyphClickable: false
                onMoved: function (value) {
                    const max = display.model.maxBrightness ?? 0;
                    if (max > 0) {
                        view.brightnessSet(display.model.displayName ?? "", Math.max(1, Math.round(value * max)));
                    }
                }
                Layout.fillWidth: true
                Layout.rightMargin: 28 + view.style.gapTight
            }
        }
    }

    // Botões em pílula, dois por linha; a lista de um botão abre embaixo da linha dele.
    Repeater {
        model: Control.rows(view.tileKeys, 2)
        delegate: ColumnLayout {
            id: line
            required property var modelData
            readonly property bool holdsMenu: modelData.indexOf(view.menu) !== -1
            spacing: view.style.gap
            Layout.fillWidth: true

            RowLayout {
                spacing: view.style.gap
                Layout.fillWidth: true

                Repeater {
                    model: line.modelData
                    delegate: QuickToggle {
                        id: toggle
                        required property string modelData
                        readonly property var tile: view.tileOf(modelData)
                        objectName: modelData
                        glyph: tile.glyph
                        title: tile.title
                        subtitle: tile.subtitle
                        checked: tile.checked
                        hasMenu: tile.menu
                        menuOpen: view.menu === modelData
                        onClicked: view.pressTile(toggle.modelData)
                        onMenuClicked: view.toggleMenu(toggle.modelData)
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                    }
                }
                // Sozinho na linha, o botão fica com metade da largura, como os outros.
                Item {
                    visible: line.modelData.length === 1
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                }
            }
            Loader {
                active: line.holdsMenu
                visible: active
                sourceComponent: view.menu === "network" ? networkMenu
                    : view.menu === "bluetooth" ? bluetoothMenu : energyMenu
                Layout.fillWidth: true
            }
        }
    }

    Component {
        id: networkMenu

        MenuCard {
            objectName: "networkMenu"
            glyph: view.networkGlyph
            title: view.networkTileTitle

            // Wi-Fi: rótulo e interruptor (só com placa Wi-Fi).
            ChoiceRow {
                objectName: "wifiSwitch"
                visible: view.wirelessAvailable
                glyph: view.wirelessEnabled ? "wifi" : "wifi-off"
                label: S.t("Wi-Fi")
                onActivated: view.wirelessToggled(!view.wirelessEnabled)
                Layout.fillWidth: true

                SwitchPill {
                    anchors.right: parent.right
                    anchors.rightMargin: view.style.gap
                    anchors.verticalCenter: parent.verticalCenter
                    checked: view.wirelessEnabled
                }
            }
            ListView {
                id: list
                model: view.connections
                clip: true
                interactive: contentHeight > height
                boundsBehavior: Flickable.StopAtBounds
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(count, 6) * 40

                delegate: ChoiceRow {
                    id: item
                    required property int index
                    required property var model
                    readonly property int connectionState: model.ConnectionState ?? 0
                    objectName: "connection" + index
                    width: ListView.view.width
                    height: 40
                    glyph: Net.glyphForType(model.Type ?? 0)
                    label: model.Name ?? ""
                    detail: connectionState === Net.ACTIVATING ? S.t("Conectando…") : (model.Section ?? "")
                    checked: connectionState === Net.ACTIVATED
                    onActivated: view.connectionToggled(item.model)
                }
            }
            Text {
                visible: list.count === 0
                text: S.t("Nenhuma conexão disponível")
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                Layout.leftMargin: view.style.gap
            }
            Separator {}
            MenuRow {
                glyph: "gear"
                label: S.t("Configurações de rede…")
                onActivated: view.settingsRequested("kcm_networkmanagement")
                Layout.fillWidth: true
            }
        }
    }
    Component {
        id: bluetoothMenu

        MenuCard {
            objectName: "bluetoothMenu"
            glyph: "bluetooth"
            title: S.t("Bluetooth")

            // Só os aparelhos pareados (os achados por perto numa busca ficam de fora, sem linha
            // nenhuma); parear um novo fica nas configurações. Muitos rolam, como as redes.
            KItemModels.KSortFilterProxyModel {
                id: paired
                sourceModel: view.bluetoothDevices
                filterRoleName: "Paired"
                filterString: "true"
            }
            ListView {
                id: devices
                model: view.bluetoothDevices ? paired : null
                clip: true
                interactive: contentHeight > height
                boundsBehavior: Flickable.StopAtBounds
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(contentHeight, 6 * 40)
                delegate: ChoiceRow {
                    required property int index
                    required property var model
                    objectName: "device" + index
                    width: ListView.view.width
                    glyph: "bluetooth"
                    label: model.Name ?? ""
                    detail: model.Connected === true ? S.t("Conectado") : ""
                    checked: model.Connected === true
                    onActivated: view.deviceToggled(model.Device ?? null)
                }
            }
            Text {
                objectName: "noDevices"
                visible: view.bluetoothEnabled && devices.count === 0
                text: S.t("Nenhum aparelho pareado")
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                Layout.leftMargin: view.style.gap
            }
            Text {
                visible: !view.bluetoothEnabled
                text: S.t("O Bluetooth está desligado")
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
                Layout.leftMargin: view.style.gap
            }
            Separator {}
            MenuRow {
                glyph: "gear"
                label: S.t("Configurações de Bluetooth…")
                onActivated: view.settingsRequested("kcm_bluetooth")
                Layout.fillWidth: true
            }
        }
    }
    Component {
        id: energyMenu

        MenuCard {
            objectName: "energyMenu"
            glyph: Control.profileGlyph(view.activeProfile)
            title: S.t("Modo de energia")

            Repeater {
                model: Control.availableProfiles(view.profiles)
                delegate: ChoiceRow {
                    required property string modelData
                    objectName: "profile-" + modelData
                    glyph: Control.profileGlyph(modelData)
                    label: view.profileNames[modelData] ?? modelData
                    checked: modelData === view.activeProfile
                    onActivated: view.profileChosen(modelData)
                    Layout.fillWidth: true
                }
            }
            Separator {}
            MenuRow {
                glyph: "gear"
                label: S.t("Configurações de energia…")
                onActivated: view.settingsRequested("kcm_powerdevilprofilesconfig")
                Layout.fillWidth: true
            }
        }
    }

    // Mídia tocando: título, artista e os controles.
    Rectangle {
        objectName: "media"
        visible: view.hasMedia
        radius: view.style.radiusLarge
        color: view.style.card
        border.color: view.style.borderSubtle
        border.width: 1
        Layout.fillWidth: true
        Layout.preferredHeight: 56

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: view.style.gap
            anchors.rightMargin: view.style.gapTight
            spacing: view.style.gap

            Rectangle {
                Layout.preferredWidth: 32
                Layout.preferredHeight: 32
                radius: view.style.radiusSmall
                color: view.style.input

                Glyph {
                    anchors.centerIn: parent
                    width: 16
                    height: 16
                    name: "music"
                    color: view.style.pink
                }
            }
            ColumnLayout {
                spacing: 0
                Layout.fillWidth: true

                // Texto puro: título e artista vêm do player.
                Text {
                    text: view.mediaTitle.length > 0 ? view.mediaTitle : S.t("Sem título")
                    textFormat: Text.PlainText
                    color: view.style.text
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.uiSize
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Text {
                    text: view.mediaArtist
                    textFormat: Text.PlainText
                    visible: text.length > 0
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }
            Repeater {
                // Um modelo fixo: o estado de cada botão vem de `button` (o foco do teclado e o leitor
                // de tela não se perdem quando o player passa de tocando a pausado).
                model: ["previous", "playPause", "next"]
                delegate: Rectangle {
                    id: control
                    required property string modelData
                    readonly property var button: view.mediaButton(control.modelData)
                    objectName: "media-" + control.modelData
                    Layout.preferredWidth: 28
                    Layout.preferredHeight: 28
                    radius: 14
                    color: (controlMouse.containsMouse || control.activeFocus) && control.button.enabled
                           ? view.style.active : "transparent"
                    activeFocusOnTab: control.button.enabled
                    Accessible.role: Accessible.Button
                    Accessible.name: control.button.name
                    Accessible.onPressAction: control.run()
                    Keys.onReturnPressed: control.run()
                    Keys.onEnterPressed: control.run()
                    Keys.onSpacePressed: control.run()

                    function run() {
                        if (!control.button.enabled) {
                            return;
                        }
                        if (control.modelData === "previous") {
                            view.mediaPrevious();
                        } else if (control.modelData === "next") {
                            view.mediaNext();
                        } else {
                            view.mediaPlayPause();
                        }
                    }

                    Glyph {
                        anchors.centerIn: parent
                        width: 14
                        height: 14
                        name: control.button.glyph
                        color: control.button.enabled ? view.style.text : view.style.textDisabled
                    }
                    MouseArea {
                        id: controlMouse
                        anchors.fill: parent
                        enabled: control.button.enabled
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: control.run()
                    }
                }
            }
        }
    }
}
