pragma ComponentBehavior: Bound

import QtQuick
import org.kde.plasma.networkmanagement as PlasmaNM
import "Connection.js" as Net

// Rede pelo módulo do Plasma para o NetworkManager (o mesmo do ícone de rede padrão, verificado no
// Plasma 6.8.4). Fica num arquivo à parte, carregado por um Loader: sem o plasma-nm, só a rede some
// das configurações rápidas. Ligar uma Wi-Fi nova pede a senha pela janela do próprio Plasma.
Item {
    id: source

    readonly property string glyph: Net.glyphFor(icon.connectionIcon, devices.wirelessDeviceAvailable)
    readonly property bool connected: glyph.indexOf("-off") === -1
    readonly property bool connecting: icon.connecting
    readonly property bool wirelessAvailable: devices.wirelessDeviceAvailable
    readonly property bool wirelessEnabled: enabledConnections.wirelessEnabled
    readonly property bool networkingEnabled: enabledConnections.networkingEnabled
    readonly property bool airplane: PlasmaNM.Configuration.airplaneModeEnabled
    readonly property var connections: connectionList
    // A conexão ligada (a primeira da lista, que o Plasma ordena com as ativas antes).
    property string activeName: ""
    property int activeType: 0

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
    component ConnectionRow: QtObject {
        required property var model
        readonly property int connectionState: model.ConnectionState ?? 0
        readonly property string name: model.Name ?? ""
        readonly property int type: model.Type ?? 0
    }

    Instantiator {
        id: rows
        model: connectionList
        delegate: ConnectionRow {
            onConnectionStateChanged: Qt.callLater(source.refresh)
            onNameChanged: Qt.callLater(source.refresh)
        }
        onObjectAdded: Qt.callLater(source.refresh)
        onObjectRemoved: Qt.callLater(source.refresh)
    }

    function refresh() {
        for (let i = 0; i < rows.count; i++) {
            const row = rows.objectAt(i) as ConnectionRow;
            if (row && row.connectionState === Net.ACTIVATED) {
                source.activeName = row.name;
                source.activeType = row.type;
                return;
            }
        }
        source.activeName = "";
        source.activeType = 0;
    }
    function toggle(connection) {
        Net.toggle(handler, connection);
    }
    function setWireless(enable) {
        handler.enableWireless(enable);
    }
    function setNetworking(enable) {
        handler.enableNetworking(enable);
    }
    // Como o applet de rede do Plasma: o NetworkManager desliga os rádios, e a configuração lembra.
    function setAirplane(enable) {
        handler.enableAirplaneMode(enable);
        PlasmaNM.Configuration.airplaneModeEnabled = enable;
    }
    // Só a marca do modo avião (os rádios ficam como estão; quem chamou liga o que quer).
    function clearAirplane() {
        PlasmaNM.Configuration.airplaneModeEnabled = false;
    }
    function scan() {
        if (source.wirelessAvailable && source.wirelessEnabled) {
            handler.requestScan();
        }
    }
}
