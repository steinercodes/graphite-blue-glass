pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.workspace.dbus as DBus
import org.kde.taskmanager as TaskManager

// Áreas de trabalho pela biblioteca do gerenciador de tarefas do Plasma; a troca usa o
// D-Bus do KWin (org.kde.KWin.setCurrentDesktop, numerado a partir de 1).
PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation

    TaskManager.VirtualDesktopInfo {
        id: desktops
    }

    fullRepresentation: WorkspacesView {
        count: Math.max(1, desktops.numberOfDesktops)
        current: Math.max(0, desktops.desktopIds.indexOf(desktops.currentDesktop))
        onActivate: function (index) {
            DBus.SessionBus.asyncCall({
                service: "org.kde.KWin",
                path: "/KWin",
                iface: "org.kde.KWin",
                member: "setCurrentDesktop",
                arguments: [new DBus.int32(index + 1)]
            });
        }
        Layout.minimumWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
    }
}
