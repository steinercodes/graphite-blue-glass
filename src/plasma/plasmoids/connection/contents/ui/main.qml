pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.networkmanagement as PlasmaNM
import "Connection.js" as Net
import "Settings.js" as Settings
import "Strings.js" as S

// Rede pelo módulo do Plasma para o NetworkManager (o mesmo do ícone de rede padrão, verificado
// no Plasma 6.8.4). Ligar uma rede Wi-Fi nova pede a senha pela janela do próprio Plasma.
PlasmoidItem {
    id: root

    readonly property string barGlyph: Net.glyphFor(icon.connectionIcon, devices.wirelessDeviceAvailable)

    preferredRepresentation: compactRepresentation
    toolTipMainText: S.t("Rede")
    // Texto puro: o nome de uma rede Wi-Fi é escolhido por quem a criou.
    toolTipSubText: status.activeConnections
    toolTipTextFormat: Text.PlainText

    PlasmaNM.NetworkStatus {
        id: status
    }
    PlasmaNM.ConnectionIcon {
        id: icon
    }
    PlasmaNM.AvailableDevices {
        id: devices
    }
    PlasmaNM.EnabledConnections {
        id: enabledConnections
    }
    PlasmaNM.Handler {
        id: handler
    }
    PlasmaNM.NetworkModel {
        id: networks
    }
    PlasmaNM.AppletProxyModel {
        id: connectionList
        sourceModel: networks
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    function toggle(connection) {
        Net.toggle(handler, connection);
    }

    compactRepresentation: BarButton {
        glyph: root.barGlyph
        dimmed: root.barGlyph.indexOf("-off") !== -1
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
    }
    fullRepresentation: ConnectionView {
        status: icon.connecting ? S.t("Conectando…") : root.barGlyph.indexOf("-off") !== -1
            ? S.t("Desconectado") : S.t("Conectado")
        barGlyph: root.barGlyph
        wirelessAvailable: devices.wirelessDeviceAvailable
        wirelessEnabled: enabledConnections.wirelessEnabled
        connections: connectionList
        onToggled: function (connection) {
            root.toggle(connection);
        }
        onWirelessToggled: function (enable) {
            handler.enableWireless(enable);
        }
        onSettingsRequested: {
            root.expanded = false;
            launcher.connectSource(Settings.command("kcm_networkmanagement"));
        }
        Layout.preferredWidth: 300
        Layout.preferredHeight: implicitHeight
    }
}
