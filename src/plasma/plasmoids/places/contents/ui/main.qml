pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import "Strings.js" as S

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation

    compactRepresentation: MenuLabel {
        text: S.t("Locais")
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        Layout.minimumWidth: implicitWidth
    }
    fullRepresentation: PlacesView {
        onOpened: function (location) {
            Qt.openUrlExternally(location);
            root.expanded = false;
        }
        Layout.preferredWidth: 230
        Layout.preferredHeight: implicitHeight
    }
}
