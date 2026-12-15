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
        onTriggered: root.now = new Date()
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
