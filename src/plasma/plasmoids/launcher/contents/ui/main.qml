pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.private.kicker as Kicker
import "Strings.js" as S

// Lançador de aplicativos pelos modelos do lançador do Plasma (org.kde.plasma.private.kicker,
// privado; o mesmo do Kickoff, verificado no Plasma 6.8.4): aplicativos e categorias do menu
// do sistema, busca do KRunner e as ações do clique direito. Declarar
// org.kde.plasma.launchermenu (metadata.json) faz a tecla Meta e o botão do dock abrirem este.
//
// O painel não é o popup do Plasma, que fica preso ao botão da barra: é uma janela de diálogo do
// Plasma (PlasmaCore.Dialog, com a moldura e o Glass do tema) centralizada na tela da barra.
PlasmoidItem {
    id: root

    readonly property Style style: Style {}
    // Chaves declaradas em contents/config/main.xml (as mesmas do Kickoff).
    readonly property string label: Plasmoid.configuration.menuLabel // qmllint disable missing-property
    readonly property string iconName: Plasmoid.configuration.icon // qmllint disable missing-property
    property var tabs: []

    preferredRepresentation: compactRepresentation
    // A tecla Meta (activated) abre e fecha a janela, não o popup do Plasma.
    activationTogglesExpanded: false
    // Sem dica no botão da barra: o texto dele já diz o que é.
    toolTipMainText: ""
    toolTipSubText: ""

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

    // Busca na web pelos atalhos web do KDE: o buscador padrão das Configurações (ou o de um prefixo,
    // como gg:), aberto no navegador padrão. Montar o endereço é local; nada sai enquanto se digita.
    Kicker.RunnerModel {
        id: webSearch
        appletInterface: root
        mergeResults: true
        runners: ["krunner_webshortcuts"]
    }

    // Endereço digitado: sites ("Ir para https://kde.org"), pastas e arquivos locais ("Abrir /etc")
    // e mailto:, abertos no navegador e nos apps padrão. Separado da busca na web porque, juntos,
    // o Plasma esconderia a busca na web quando há um endereço. Não roda comandos (verificado no
    // Plasma 6.8.4: `ls -la` e `/usr/bin/ls` não dão resultado).
    Kicker.RunnerModel {
        id: locationSearch
        appletInterface: root
        mergeResults: true
        runners: ["locations"]
    }

    Connections {
        target: Plasmoid
        function onActivated() {
            root.toggle();
        }
    }

    // Resolução ou tela trocada com o lançador aberto: volta ao centro.
    onScreenGeometryChanged: {
        if (dialog.visible) {
            dialog.center();
        }
    }

    // Um clique no botão da barra com a janela aberta: a janela fecha ao perder o foco, logo antes
    // do clique; sem este intervalo, o clique a abriria de novo.
    function toggle() {
        if (dialog.visible) {
            dialog.visible = false;
        } else if (Date.now() - dialog.hiddenAt > 250) {
            dialog.centerAndShow();
        }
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
            dialog.visible = false;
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
                    dialog.visible = false;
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

        readonly property bool open: dialog.visible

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
            onClicked: root.toggle()
        }
    }

    // Nunca aberta (o painel é a janela abaixo), mas necessária: sem `fullRepresentation`, o Plasma
    // não cria o `compactRepresentation` e o botão some da barra (libplasma, appletquickitem.cpp:
    // "If no fullRepresentation was defined, we won't create compact and expander either").
    fullRepresentation: Item {}

    PlasmaCore.Dialog {
        id: dialog

        property double hiddenAt: 0

        location: PlasmaCore.Types.Floating
        flags: Qt.WindowStaysOnTopHint
        hideOnWindowDeactivate: true
        backgroundHints: PlasmaCore.Dialog.StandardBackground
        visible: false

        // No centro da tela da barra, seja qual for a resolução.
        function center() {
            const screen = root.screenGeometry;
            x = Math.round(screen.x + Math.max(0, (screen.width - width) / 2));
            y = Math.round(screen.y + Math.max(0, (screen.height - height) / 2));
        }

        function centerAndShow() {
            center();
            visible = true;
            view.reset();
            requestActivate();
        }

        onVisibleChanged: {
            if (!visible) {
                hiddenAt = Date.now();
                menu.close();
            }
        }

        mainItem: LauncherView {
            id: view
            width: implicitWidth
            height: implicitHeight
            tabs: root.tabs
            results: search.count > 0 ? search.modelForRow(0) : null
            resultsReady: !search.querying && search.query === query
            location: locationSearch.count > 0 ? locationSearch.modelForRow(0) : null
            locationReady: !locationSearch.querying && locationSearch.query === query
            web: webSearch.count > 0 ? webSearch.modelForRow(0) : null
            webReady: !webSearch.querying && webSearch.query === query
            onQueryChanged: {
                search.query = query;
                locationSearch.query = query;
                webSearch.query = query;
            }
            onLaunched: (model, row) => root.launch(model, row)
            onOptionLaunched: kind => root.launch((kind === "web" ? webSearch : locationSearch).modelForRow(0), 0)
            onMenuRequested: (model, row, actions, item) => root.openMenu(model, row, actions, item)
            onCloseRequested: dialog.visible = false
        }
    }
}
