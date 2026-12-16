pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.private.sessions as Sessions
import "Strings.js" as S

// Ações da sessão pelo módulo de sessões do Plasma (privado; o mesmo do lançador padrão,
// verificado no Plasma 6.8.4). Sair, reiniciar e desligar pedem confirmação do Plasma.
PlasmoidItem {
    id: root

    readonly property var apps: ({
        settings: "systemsettings",
        monitor: "org.kde.plasma-systemmonitor",
        terminal: "org.kde.konsole"
    })

    preferredRepresentation: compactRepresentation

    Sessions.SessionManagement {
        id: session
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    function run(action) {
        root.expanded = false;
        if (action in root.apps) {
            launcher.connectSource("kstart --application " + root.apps[action]);
        } else if (action === "lock") {
            session.lock();
        } else if (action === "logout") {
            session.requestLogout();
        } else if (action === "reboot") {
            session.requestReboot();
        } else if (action === "shutdown") {
            session.requestShutdown();
        }
    }

    compactRepresentation: MenuLabel {
        text: S.t("Sistema")
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        Layout.minimumWidth: implicitWidth
    }
    fullRepresentation: SessionView {
        onTriggered: function (action) {
            root.run(action);
        }
        Layout.preferredWidth: 240
        Layout.preferredHeight: implicitHeight
    }
}
