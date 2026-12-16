pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.workspace.calendar as PlasmaCalendar

PlasmoidItem {
    id: root

    property date now: new Date()

    preferredRepresentation: compactRepresentation
    toolTipMainText: now.toLocaleDateString(Qt.locale(), Locale.LongFormat)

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

    compactRepresentation: TopClockView {
        now: root.now
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        Layout.minimumWidth: implicitWidth
    }
    fullRepresentation: PlasmaCalendar.MonthView {
        today: root.now
        Layout.preferredWidth: 320
        Layout.preferredHeight: 300
    }
}
