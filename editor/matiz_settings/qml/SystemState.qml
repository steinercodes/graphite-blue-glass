pragma ComponentBehavior: Bound

import QtQuick
import org.kde.notificationmanager as Notifications
import org.kde.plasma.workspace.dbus as DBus
import "quicksettings/Control.js" as Control
import "quicksettings/Notices.js" as Notices
import "quicksettings/Sound.js" as Sound

// O sistema para as páginas Som, Rede, Bluetooth, Tela e brilho, Energia e Notificações (ADR 0020,
// etapa 4), com o código das configurações rápidas da barra: as mesmas fontes (SoundSource,
// NetworkSource, BluetoothSource, BrightnessSource, do widget org.graphiteblue.controlcenter, pela
// pasta `quicksettings`; matiz_settings.quick) e as mesmas regras em JS. Cada fonte num Loader: sem
// o módulo do Plasma dela, só a página dela fica sem dados. Este arquivo também é carregado por um
// Loader em Main.qml: sem os módulos de notificação e D-Bus do Plasma, as páginas de sistema avisam
// e o resto do app segue.
Item {
    id: state

    // Som (plasma-pa). 100% ou 150% com "Volume acima de 100%", como na barra.
    readonly property var sound: soundLoader.status === Loader.Ready ? soundLoader.item : null
    readonly property var sink: sound ? sound.sink : null
    readonly property var mic: sound ? sound.mic : null
    readonly property real maxLevel: sound !== null && sound.overAmplify ? 1.5 : 1
    readonly property real level: sink ? sink.volume / Sound.NORMAL_VOLUME : 0
    readonly property real micLevel: mic ? mic.volume / Sound.NORMAL_VOLUME : 0
    // Rede (plasma-nm), Bluetooth (BluezQt) e brilho (PowerDevil).
    readonly property var net: netLoader.status === Loader.Ready ? netLoader.item : null
    readonly property var bt: btLoader.status === Loader.Ready ? btLoader.item : null
    readonly property var screens: brightnessLoader.status === Loader.Ready ? brightnessLoader.item : null
    // Luz noturna (KWin), perfis de energia (power-profiles-daemon) e bateria (UPower).
    readonly property string nightState: Control.nightState(nightLight.properties.available === true,
                                                            nightLight.properties.enabled === true,
                                                            nightLight.properties.inhibited === true)
    readonly property var night: nightLight.properties
    readonly property var profiles: {
        const list = powerProfiles.properties.Profiles ?? [];
        const names = [];
        for (let i = 0; i < list.length; i++)
            names.push(String(list[i].Profile));
        return Control.availableProfiles(names);
    }
    readonly property string activeProfile: String(powerProfiles.properties.ActiveProfile ?? "")
    readonly property bool hasBattery: battery.properties.IsPresent === true
    readonly property int batteryPercent: Math.round(Number(battery.properties.Percentage ?? 0))
    readonly property bool batteryCharging: [1, 4, 5].indexOf(Number(battery.properties.State ?? 0)) !== -1
    // Não perturbe; `now` anda de minuto em minuto (um Não perturbe com prazo acaba sozinho).
    property date now: new Date()
    readonly property bool dnd: Notices.dndActive(notificationSettings.notificationsInhibitedUntil,
                                                  notificationSettings.notificationsInhibitedByApplication, state.now)
    readonly property var notificationSettings: notificationSettings

    Loader {
        id: soundLoader
        source: Qt.resolvedUrl("quicksettings/SoundSource.qml")
    }
    Loader {
        id: netLoader
        source: Qt.resolvedUrl("quicksettings/NetworkSource.qml")
    }
    Loader {
        id: btLoader
        source: Qt.resolvedUrl("quicksettings/BluetoothSource.qml")
    }
    Loader {
        id: brightnessLoader
        source: Qt.resolvedUrl("quicksettings/BrightnessSource.qml")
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
    DBus.Properties {
        id: battery
        busType: DBus.BusType.System
        service: "org.freedesktop.UPower"
        path: "/org/freedesktop/UPower/devices/DisplayDevice"
        iface: "org.freedesktop.UPower.Device"
    }
    Timer {
        interval: 60000
        repeat: true
        running: true
        onTriggered: state.now = new Date()
    }

    // A regra da barra (Sound.setLevel): sem pular para o limite quem já estava acima dele.
    function setLevel(device, value, maximum) {
        Sound.setLevel(device, value, maximum);
    }
    function toggleMute(device) {
        if (device)
            device.muted = !device.muted;
    }
    // Ligar um rádio com o modo avião ligado tira só a marca do modo avião, como na barra.
    function leaveAirplane() {
        if (state.net && state.net.airplane)
            state.net.clearAirplane();
    }
    function setWireless(enable) {
        if (enable)
            state.leaveAirplane();
        state.net.setWireless(enable);
    }
    function setBluetooth(enable) {
        if (enable)
            state.leaveAirplane();
        state.bt.setEnabled(enable);
    }
    function toggleDnd() {
        state.now = new Date();
        Notices.toggleQuiet(notificationSettings, state.now);
    }
    function chooseProfile(profile) {
        if (profile.length === 0)
            return;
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
}
