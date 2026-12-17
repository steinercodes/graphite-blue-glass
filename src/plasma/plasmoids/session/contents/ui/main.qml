pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import "Settings.js" as Settings
import "Strings.js" as S

// Menu "Sistema": abre os aplicativos do sistema; "Configurações" abre as Configurações do Matiz
// (sem elas, as do KDE). As ações da sessão ficam no botão da ponta direita da barra
// (org.graphiteblue.power).
PlasmoidItem {
    id: root

    readonly property var apps: ({
        monitor: "org.kde.plasma-systemmonitor",
        terminal: "org.kde.konsole"
    })

    preferredRepresentation: compactRepresentation

    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    function run(action) {
        root.expanded = false;
        if (action === "settings") {
            launcher.connectSource(Settings.command(""));
        } else if (action in root.apps) {
            launcher.connectSource("kstart --application " + root.apps[action]);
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
