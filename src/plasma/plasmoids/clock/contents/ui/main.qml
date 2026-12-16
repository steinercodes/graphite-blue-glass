pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

PlasmoidItem {
    id: root

    property date now: new Date()

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation

    Timer {
        interval: 1000
        running: true
        repeat: true
        // O tique de 1 s acerta a hora logo depois de suspender, mas a hora mostrada só muda por
        // minuto: trocar `now` a cada segundo redesenharia o widget 86 400 vezes por dia.
        onTriggered: {
            const time = new Date();
            if (Math.floor(time.getTime() / 60000) !== Math.floor(root.now.getTime() / 60000)) {
                root.now = time;
            }
        }
    }

    fullRepresentation: ClockView {
        now: root.now
        Layout.minimumWidth: implicitWidth
        Layout.minimumHeight: implicitHeight
    }
}
