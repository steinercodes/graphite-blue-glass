pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.workspace.dbus as DBus
import org.kde.ksysguard.sensors as Sensors

PlasmoidItem {
    id: root

    readonly property int samples: 40
    property var history: []
    property string connection: ""

    Plasmoid.backgroundHints: PlasmaCore.Types.StandardBackground
    preferredRepresentation: fullRepresentation

    Sensors.Sensor {
        id: downloadSensor
        sensorId: "network/all/download"
        updateRateLimit: 1500
        onValueChanged: {
            if (value !== undefined) {
                root.history = root.history.concat([value]).slice(-root.samples);
            }
        }
    }
    Sensors.Sensor {
        id: uploadSensor
        sensorId: "network/all/upload"
        updateRateLimit: 1500
    }

    // Nome da conexão principal, pelo NetworkManager (somente leitura). O retorno é um
    // DBusPendingReply; o valor fica em `.value` (verificado no Plasma 6.8.4).
    function property(path, iface, name, done) {
        DBus.SystemBus.asyncCall({
            service: "org.freedesktop.NetworkManager",
            path: path,
            iface: "org.freedesktop.DBus.Properties",
            member: "Get",
            arguments: [new DBus.string(iface), new DBus.string(name)]
        }, done, function () {
            root.connection = "";
        });
    }
    function refreshConnection() {
        property("/org/freedesktop/NetworkManager", "org.freedesktop.NetworkManager", "PrimaryConnection",
            function (active) {
                var path = String(active.value);
                if (path.length < 2) {
                    root.connection = "";
                    return;
                }
                property(path, "org.freedesktop.NetworkManager.Connection.Active", "Id", function (id) {
                    root.connection = String(id.value);
                });
            });
    }
    Timer {
        interval: 30000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refreshConnection()
    }

    fullRepresentation: NetworkView {
        connection: root.connection
        download: downloadSensor.value === undefined ? NaN : downloadSensor.value
        upload: uploadSensor.value === undefined ? NaN : uploadSensor.value
        history: root.history
        Layout.minimumWidth: 220
        Layout.minimumHeight: implicitHeight
    }
}
