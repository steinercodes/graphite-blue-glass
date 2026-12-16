pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.private.kicker as Kicker
import "Strings.js" as S

// Lançador de aplicativos pelos modelos do lançador do Plasma (org.kde.plasma.private.kicker,
// privado; o mesmo do Kickoff, verificado no Plasma 6.8.4): aplicativos e categorias do menu
// do sistema, busca do KRunner e as ações do clique direito. Declarar
// org.kde.plasma.launchermenu (metadata.json) faz a tecla Meta e o botão do dock abrirem este.
PlasmoidItem {
    id: root

    readonly property Style style: Style {}
    // Chaves declaradas em contents/config/main.xml (as mesmas do Kickoff).
    readonly property string label: Plasmoid.configuration.menuLabel // qmllint disable missing-property
    readonly property string iconName: Plasmoid.configuration.icon // qmllint disable missing-property
    property var tabs: []

    preferredRepresentation: compactRepresentation

    // Aplicativos: a primeira linha é "todos os aplicativos"; depois vêm as categorias do menu.
    Kicker.RootModel {
        id: apps
        autoPopulate: false
        appletInterface: root
        appNameFormat: 0
        flat: false
        sorted: true
        showSeparators: false
        showAllApps: true
        showAllAppsCategorized: false
        showTopLevelItems: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        showFavoritesPlaceholder: false

        Component.onCompleted: refresh()
        onRefreshed: root.rebuildTabs()
        onCountChanged: root.rebuildTabs()
    }

    // Busca: aplicativos (com as ações deles) e páginas das Configurações do sistema.
    Kicker.RunnerModel {
        id: search
        appletInterface: root
        mergeResults: true
        runners: ["krunner_services", "krunner_systemsettings"]
    }

    function rebuildTabs() {
        const list = [];
        for (let row = 0; row < apps.count; row++) {
            const model = apps.modelForRow(row);
            if (!model) {
                continue; // separador
            }
            if (model.description === "KICKER_ALL_MODEL") {
                list.unshift({ label: S.t("Todos"), model: model });
            } else {
                list.push({ label: apps.labelForRow(row), model: model });
            }
        }
        tabs = list;
    }

    function launch(model, row) {
        if (model && model.trigger(row, "", null)) {
            root.expanded = false;
        }
    }

    // Clique direito: as ações que o modelo oferece para o item (ações do app, editar...).
    PlasmaExtras.Menu {
        id: menu

        property var model: null
        property int row: -1
        property var actions: null

        placement: PlasmaExtras.Menu.BottomPosedLeftAlignedPopup
    }
    Instantiator {
        active: menu.actions !== null
        model: menu.actions
        delegate: PlasmaExtras.MenuItem {
            required property var modelData
            text: modelData.text ?? ""
            icon: modelData.icon ?? null
            separator: modelData.type === "separator"
            section: modelData.type === "title"
            enabled: modelData.type !== "title" && (modelData.enabled ?? true)
            onClicked: {
                if (menu.model.trigger(menu.row, modelData.actionId, modelData.actionArgument)) {
                    root.expanded = false;
                }
            }
        }
        onObjectAdded: (index, object) => menu.addMenuItem(object)
        onObjectRemoved: (index, object) => menu.removeMenuItem(object)
    }

    function openMenu(model, row, actions, item) {
        const list = actions ? Array.from(actions) : [];
        if (list.length === 0) {
            return;
        }
        menu.model = model;
        menu.row = row;
        menu.actions = list;
        menu.visualParent = item;
        menu.openRelative();
    }

    compactRepresentation: Item {
        id: button

        readonly property bool open: root.expanded

        implicitWidth: row.implicitWidth + 2 * root.style.gap
        implicitHeight: 24
        Layout.minimumWidth: implicitWidth

        Rectangle {
            anchors.fill: parent
            radius: root.style.radiusSmall
            color: button.open || mouse.containsMouse ? root.style.active : "transparent"
        }
        RowLayout {
            id: row
            anchors.centerIn: parent
            spacing: root.style.gapTight

            Kirigami.Icon {
                source: root.iconName
                Layout.preferredWidth: 18
                Layout.preferredHeight: 18
            }
            Text {
                text: root.label.length > 0 ? root.label : S.t("Aplicativos")
                textFormat: Text.PlainText
                color: button.open || mouse.containsMouse ? root.style.text : root.style.textSecondary
                font.family: root.style.uiFamily
                font.pointSize: root.style.uiSize
            }
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            onClicked: root.expanded = !root.expanded
        }
    }

    fullRepresentation: LauncherView {
        id: view
        tabs: root.tabs
        results: search.count > 0 ? search.modelForRow(0) : null
        resultsReady: !search.querying && search.query === query
        onQueryChanged: search.query = query
        onLaunched: (model, row) => root.launch(model, row)
        onMenuRequested: (model, row, actions, item) => root.openMenu(model, row, actions, item)
        onCloseRequested: root.expanded = false
        Layout.preferredWidth: implicitWidth
        Layout.preferredHeight: implicitHeight
        Layout.minimumWidth: implicitWidth
        Layout.minimumHeight: implicitHeight

        Connections {
            target: root
            function onExpandedChanged() {
                if (root.expanded) {
                    view.reset();
                }
            }
        }
    }
}
