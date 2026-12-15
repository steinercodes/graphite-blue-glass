pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.ksysguard.sensors as Sensors

PlasmoidItem {
    id: root

    Plasmoid.backgroundHints: PlasmaCore.Types.StandardBackground
    preferredRepresentation: fullRepresentation

    Sensors.Sensor {
        id: cpuSensor
        sensorId: "cpu/all/usage"
        updateRateLimit: 2000
    }
    Sensors.Sensor {
        id: memorySensor
        sensorId: "memory/physical/usedPercent"
        updateRateLimit: 2000
    }
    Sensors.Sensor {
        id: diskSensor
        sensorId: "disk/all/usedPercent"
        updateRateLimit: 10000
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    fullRepresentation: SystemView {
        cpu: cpuSensor.value === undefined ? NaN : cpuSensor.value
        memory: memorySensor.value === undefined ? NaN : memorySensor.value
        disk: diskSensor.value === undefined ? NaN : diskSensor.value
        onOpenMonitor: launcher.connectSource("kstart --application org.kde.plasma-systemmonitor")
        Layout.minimumWidth: 220
        Layout.minimumHeight: implicitHeight
    }
}
