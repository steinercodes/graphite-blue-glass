pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.private.mpris as Mpris
import org.kde.plasma.private.sessions as Sessions
import org.kde.notificationmanager as Notifications
import org.kde.plasma.workspace.dbus as DBus
import "Control.js" as Control
import "Notices.js" as Notices
import "Sound.js" as Sound
import "Strings.js" as S

// Configurações rápidas, como o menu do sistema do GNOME: na barra, uma pílula com a rede, o som
// e a energia (ou a bateria); no popup, tudo o que os ícones de rede, som e da Central de controle
// faziam, e mais. Módulos do Plasma (verificados no Plasma 6.8.4): som pelo PulseAudio, brilho pelo
// PowerDevil, Não perturbe pelas configurações de notificação, Luz noturna pelo KWin, mídia pelo
// MPRIS, sessão pelo módulo de sessões e bateria pelo UPower. O perfil de energia vem do
// power-profiles-daemon (D-Bus do sistema, a mesma API do GNOME): o do PowerDevil devolve a lista
// vazia em máquinas sem driver de plataforma, como a de referência. Rede e Bluetooth ficam em
// arquivos à parte (NetworkSource, BluetoothSource), para o resto funcionar sem esses módulos.
PlasmoidItem {
    id: root

    // Fim do volume: 100%, ou 150% com "Volume acima de 100%" ligado. A opção é a do sistema
    // (RaiseMaximumVolume no plasmaparc, a mesma do applet de volume do Plasma), e 150% é o limite
    // que o Plasma usa com ela (Plasma 6.8.4).
    readonly property var sound: soundSource.status === Loader.Ready ? soundSource.item as SoundSource : null
    readonly property real maxLevel: sound !== null && sound.overAmplify ? 1.5 : 1
    readonly property var sink: sound ? sound.sink : null
    readonly property var mic: sound ? sound.mic : null
    // O nível de verdade, mesmo acima do limite (outro programa pode ter posto 120%): a porcentagem
    // mostrada é sempre a real.
    readonly property real level: sink ? sink.volume / Sound.NORMAL_VOLUME : 0
    readonly property bool networkMenuOpen: {
        const view = root.fullRepresentationItem as QuickSettingsView;
        return view !== null && view.menu === "network";
    }
    readonly property var screens: brightnessSource.status === Loader.Ready
        ? brightnessSource.item as BrightnessSource : null
    readonly property bool muted: !sink || sink.muted
    readonly property var player: mpris.currentPlayer
    readonly property var net: network.status === Loader.Ready ? network.item : null
    readonly property var bt: bluetooth.status === Loader.Ready && (bluetooth.item as BluetoothSource).available
        ? bluetooth.item : null
    readonly property bool hasBattery: battery.properties.IsPresent === true
    readonly property int batteryPercent: Math.round(Number(battery.properties.Percentage ?? 0))
    // UPower: 1 carregando, 4 carregada, 5 esperando carregar.
    readonly property bool batteryCharging: [1, 4, 5].indexOf(Number(battery.properties.State ?? 0)) !== -1
    readonly property string nightState: Control.nightState(nightLight.properties.available === true,
                                                            nightLight.properties.enabled === true,
                                                            nightLight.properties.inhibited === true)
    readonly property var profileList: {
        const list = powerProfiles.properties.Profiles ?? [];
        const names = [];
        for (let i = 0; i < list.length; i++) {
            names.push(String(list[i].Profile));
        }
        return names;
    }
    // Na barra, como no GNOME: rede, os estados ligados que pedem atenção, som e energia.
    readonly property var barGlyphs: {
        const list = [];
        if (root.net) {
            list.push({ name: root.net.glyph, dimmed: !root.net.connected });
        }
        if (root.net && root.net.airplane) {
            list.push({ name: "airplane", dimmed: false });
        }
        if (root.bt && root.bt.connectedCount > 0) {
            list.push({ name: "bluetooth", dimmed: false });
        }
        // A lua só com o filtro agindo de fato (de dia, com horário, a Luz noturna fica ligada sem agir).
        if (root.nightState === "on" && nightLight.properties.running === true
                && nightLight.properties.daylight !== true) {
            list.push({ name: "moon", dimmed: false });
        }
        // Sem o módulo de som ou sem saída, nada de som na barra (e não um alto-falante cortado).
        if (root.sink) {
            list.push({ name: Sound.glyphFor(root.level, root.muted), dimmed: root.muted });
        }
        list.push({ name: root.hasBattery ? (root.batteryCharging ? "bolt" : "battery") : "power", dimmed: false });
        return list;
    }
    property date now: new Date()

    preferredRepresentation: compactRepresentation
    toolTipMainText: S.t("Configurações rápidas")
    toolTipSubText: !sink ? S.t("Nenhuma saída") : sink.muted ? S.t("Sem som")
        : S.t("Volume: %1%").arg(Math.round(level * 100))

    Loader {
        id: network
        source: "NetworkSource.qml"
    }
    Loader {
        id: bluetooth
        source: "BluetoothSource.qml"
    }
    Loader {
        id: soundSource
        source: "SoundSource.qml"
    }
    Loader {
        id: brightnessSource
        source: "BrightnessSource.qml"
    }
    // Com a lista de redes aberta, uma busca nova de tempos em tempos, como o applet de rede do
    // Plasma: as redes Wi-Fi aparecem e somem sem precisar fechar e abrir a lista.
    Timer {
        interval: 15000
        repeat: true
        running: root.expanded && root.net !== null && root.networkMenuOpen
        onTriggered: root.net.scan()
    }
    Mpris.Mpris2Model {
        id: mpris
    }
    Sessions.SessionManagement {
        id: session
    }
    Notifications.Settings {
        id: notificationSettings
        live: true
    }
    DBus.Properties {
        id: nightLight
        busType: DBus.BusType.Session
        service: "org.kde.KWin"
        path: "/org/kde/KWin/NightLight"
        iface: "org.kde.KWin.NightLight"
    }
    DBus.Properties {
        id: powerProfiles
        busType: DBus.BusType.System
        service: "net.hadess.PowerProfiles"
        path: "/net/hadess/PowerProfiles"
        iface: "net.hadess.PowerProfiles"
    }
    // A bateria que o UPower mostra ao sistema (a soma das baterias); num desktop, IsPresent é falso.
    DBus.Properties {
        id: battery
        busType: DBus.BusType.System
        service: "org.freedesktop.UPower"
        path: "/org/freedesktop/UPower/devices/DisplayDevice"
        iface: "org.freedesktop.UPower.Device"
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }
    // O Não perturbe com prazo acaba sozinho: confere a hora uma vez por minuto, com o popup aberto.
    Timer {
        interval: 60000
        repeat: true
        running: root.expanded
        triggeredOnStart: true
        onTriggered: root.now = new Date()
    }

    function run(command) {
        root.expanded = false;
        launcher.connectSource(command);
    }
    function openSettings(module) {
        root.run("kstart -- systemsettings " + module);
    }
    function toggleDnd() {
        root.now = new Date();
        Notices.toggleQuiet(notificationSettings, root.now);
    }
    function toggleNight() {
        if ((root.nightState === "on" || root.nightState === "paused") && root.screens !== null) {
            root.screens.toggleNightLight();
        } else {
            root.openSettings("kcm_nightlight");
        }
    }
    // O variant leva o texto do JavaScript: um DBus.string dentro dele não chega ao destino
    // ("Unregistered type Plasma::DBus::STRING", verificado no Plasma 6.8.4).
    function chooseProfile(profile) {
        if (profile.length === 0) {
            return;
        }
        DBus.SystemBus.asyncCall({
            service: "net.hadess.PowerProfiles",
            path: "/net/hadess/PowerProfiles",
            iface: "org.freedesktop.DBus.Properties",
            member: "Set",
            arguments: [new DBus.string("net.hadess.PowerProfiles"), new DBus.string("ActiveProfile"),
                new DBus.variant(String(profile))]
        }, function () {}, function (reply) {
            console.warn("Matiz: o perfil de energia não mudou:", reply.error ? reply.error.message : "");
        });
    }
    // Nível de 0 a `maximum` (1 é 100%); subir o volume tira o mudo, como nos outros sistemas.
    function setLevel(device, value, maximum) {
        if (!device || !device.volumeWritable) {
            return;
        }
        // Abaixo do limite, ou abaixando um volume que já estava acima dele (posto por outro programa).
        const level = Math.max(0, Math.min(Math.max(maximum, device.volume / Sound.NORMAL_VOLUME), value));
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
    // Sair, reiniciar e desligar pedem confirmação do Plasma; suspender e bloquear, não.
    function sessionAction(action) {
        root.expanded = false;
        if (action === "lock") {
            session.lock();
        } else if (action === "suspend") {
            session.suspend();
        } else if (action === "reboot") {
            session.requestReboot();
        } else if (action === "shutdown") {
            session.requestShutdown();
        } else if (action === "logout") {
            session.requestLogout();
        }
    }
    // O botão de rede: com placa Wi-Fi, liga e desliga o Wi-Fi (com a rede toda desligada, religa
    // a rede); sem ela, liga e desliga a rede (como no applet do Plasma).
    function toggleNetwork() {
        if (root.net.wirelessAvailable && !root.net.networkingEnabled) {
            root.net.setNetworking(true);
        } else if (root.net.wirelessAvailable) {
            root.setWireless(!root.net.wirelessEnabled);
        } else {
            root.net.setNetworking(!root.net.networkingEnabled);
        }
    }

    // Ligar um rádio com o modo avião ligado tira só a marca do modo avião e liga só esse rádio,
    // como no GNOME: sair do modo avião pelo plasma-nm religaria também os outros rádios.
    function leaveAirplane() {
        if (root.net && root.net.airplane) {
            root.net.clearAirplane();
        }
    }
    function setWireless(enable) {
        if (enable) {
            root.leaveAirplane();
        }
        root.net.setWireless(enable);
    }
    function toggleBluetooth() {
        const enable = !root.bt.operational;
        if (enable) {
            root.leaveAirplane();
        }
        root.bt.setEnabled(enable);
    }

    compactRepresentation: BarButton {
        glyphs: root.barGlyphs
        label: root.hasBattery ? root.batteryPercent + "%" : ""
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        onMiddleClicked: root.toggleMute(root.sink)
        onStepped: function (steps) {
            const next = Sound.stepLevel(root.level, steps * 0.05, root.maxLevel);
            if (next >= 0) {
                root.setLevel(root.sink, next, root.maxLevel);
            }
        }
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
    }
    fullRepresentation: QuickSettingsView {
        id: panel

        hasBattery: root.hasBattery
        batteryPercent: root.batteryPercent
        batteryCharging: root.batteryCharging
        canLock: session.canLock
        canSuspend: session.canSuspend
        canReboot: session.canReboot
        canShutdown: session.canShutdown
        canLogout: session.canLogout
        hasSound: root.sink !== null
        soundLevel: root.level
        soundMaximum: root.maxLevel
        overAmplify: root.sound !== null && root.sound.overAmplify
        soundMuted: root.muted
        outputs: root.sound ? root.sound.sinks : null
        currentOutput: root.sink ? root.sink.name : ""
        hasInput: root.mic !== null
        inputLevel: root.mic ? root.mic.volume / Sound.NORMAL_VOLUME : 0
        inputMuted: !root.mic || root.mic.muted
        displays: root.screens ? root.screens.displays : null
        hasNetwork: root.net !== null
        networkGlyph: root.net ? root.net.glyph : "ethernet"
        networkConnected: root.net !== null && root.net.connected
        networkConnecting: root.net !== null && root.net.connecting
        networkName: root.net ? root.net.activeName : ""
        networkType: root.net ? root.net.activeType : 0
        networkingEnabled: root.net === null || root.net.networkingEnabled
        wirelessAvailable: root.net !== null && root.net.wirelessAvailable
        wirelessEnabled: root.net !== null && root.net.wirelessEnabled
        connections: root.net ? root.net.connections : null
        hasBluetooth: root.bt !== null
        bluetoothEnabled: root.bt !== null && root.bt.operational
        bluetoothConnected: root.bt ? root.bt.connectedCount : 0
        bluetoothName: root.bt ? root.bt.connectedName : ""
        bluetoothDevices: root.bt ? root.bt.devices : null
        airplaneAvailable: root.net !== null && (root.net.wirelessAvailable || root.bt !== null)
        airplane: root.net !== null && root.net.airplane
        profiles: root.profileList
        activeProfile: String(powerProfiles.properties.ActiveProfile ?? "")
        nightState: root.nightState
        dndActive: Notices.dndActive(notificationSettings.notificationsInhibitedUntil,
                                     notificationSettings.notificationsInhibitedByApplication, root.now)
        hasMedia: root.player !== null
        mediaTitle: root.player ? root.player.track : ""
        mediaArtist: root.player ? root.player.artist : ""
        mediaPlaying: root.player !== null && root.player.playbackStatus === Mpris.PlaybackStatus.Playing
        canPrevious: root.player !== null && root.player.canGoPrevious
        canNext: root.player !== null && root.player.canGoNext
        canPlay: root.player !== null && root.player.canControl && root.player.canPlay
        canPause: root.player !== null && root.player.canControl && root.player.canPause

        onSoundMoved: function (value) {
            root.setLevel(root.sink, value, root.maxLevel);
        }
        onSoundMuteToggled: root.toggleMute(root.sink)
        onOverAmplifyToggled: function (on) {
            root.sound.setOverAmplify(on);
        }
        onOutputChosen: function (device) {
            if (device) {
                device.default = true;
            }
        }
        onInputMoved: function (value) {
            root.setLevel(root.mic, value, 1);
        }
        onInputMuteToggled: root.toggleMute(root.mic)
        onBrightnessSet: function (displayName, value) {
            root.screens.setBrightness(displayName, value);
        }
        onNetworkToggled: root.toggleNetwork()
        onWirelessToggled: function (enable) {
            root.setWireless(enable);
        }
        onConnectionToggled: function (connection) {
            root.net.toggle(connection);
        }
        onNetworkMenuOpened: root.net.scan()
        onBluetoothToggled: root.toggleBluetooth()
        onDeviceToggled: function (device) {
            root.bt.toggleDevice(device);
        }
        onAirplaneToggled: root.net.setAirplane(!root.net.airplane)
        onProfileChosen: function (profile) {
            root.chooseProfile(profile);
        }
        onNightToggled: root.toggleNight()
        onDndToggled: root.toggleDnd()
        onMediaPlayPause: root.player.PlayPause()
        onMediaPrevious: root.player.Previous()
        onMediaNext: root.player.Next()
        onScreenshotRequested: root.run("kstart -- spectacle")
        onSettingsRequested: function (module) {
            root.openSettings(module);
        }
        onSessionRequested: function (action) {
            root.sessionAction(action);
        }

        // Ao fechar, as listas abertas fecham também.
        Connections {
            target: root
            function onExpandedChanged() {
                if (!root.expanded) {
                    panel.menu = "";
                }
            }
        }

        // Mínimo, além de preferido: o Plasma guarda o tamanho do popup de antes (popupWidth).
        Layout.minimumWidth: 360
        Layout.preferredWidth: 360
        Layout.preferredHeight: implicitHeight
        Layout.minimumHeight: implicitHeight
        Layout.maximumHeight: implicitHeight
    }
}
