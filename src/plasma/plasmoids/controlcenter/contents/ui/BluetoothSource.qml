pragma ComponentBehavior: Bound

import QtQuick
import org.kde.bluezqt as BluezQt

// Bluetooth pelo BluezQt (o mesmo do ícone de Bluetooth do Plasma). Fica num arquivo à parte,
// carregado por um Loader: sem o módulo, só o Bluetooth some das configurações rápidas. Sem
// adaptador (a máquina de referência não tem), o botão não aparece.
Item {
    id: source

    readonly property bool available: BluezQt.Manager.adapters.length > 0
    readonly property bool operational: BluezQt.Manager.bluetoothOperational
    readonly property var devices: devicesModel
    // Aparelhos ligados agora: quantos e o nome do primeiro.
    property int connectedCount: 0
    property string connectedName: ""

    component DeviceRow: QtObject {
        required property var model
        readonly property bool connected: model.Connected === true
        readonly property string name: model.Name ?? ""
    }

    BluezQt.DevicesModel {
        id: devicesModel
    }
    Instantiator {
        id: rows
        model: devicesModel
        delegate: DeviceRow {
            onConnectedChanged: Qt.callLater(source.refresh)
        }
        onObjectAdded: Qt.callLater(source.refresh)
        onObjectRemoved: Qt.callLater(source.refresh)
    }

    function refresh() {
        let count = 0;
        let first = "";
        for (let i = 0; i < rows.count; i++) {
            const row = rows.objectAt(i) as DeviceRow;
            if (row && row.connected) {
                count++;
                first = first || row.name;
            }
        }
        source.connectedCount = count;
        source.connectedName = first;
    }
    // Como o applet de Bluetooth do Plasma: desbloqueia o rádio e liga os adaptadores, ou o contrário.
    function setEnabled(enable) {
        BluezQt.Manager.bluetoothBlocked = !enable;
        for (let i = 0; i < BluezQt.Manager.adapters.length; i++) {
            BluezQt.Manager.adapters[i].powered = enable;
        }
    }
    function toggleDevice(device) {
        if (!device) {
            return;
        }
        if (device.connected) {
            device.disconnectFromDevice();
        } else {
            device.connectToDevice();
        }
    }
}
