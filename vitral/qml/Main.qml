// Vitral (ADR 0014): janela sem moldura do sistema, como na referência 2.
// Cores, raios, fontes e símbolos vêm de `theme.data` (build/<tema>/<modo>/vitral/theme.json).
// Abas e painel dividido vêm do TabModel; barra de ferramentas, detalhes, barra lateral e
// atalhos agem sobre o painel ativo (`folder`).
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: window
    required property var theme
    required property var tabs
    required property var places
    required property var operations
    required property string initialView
    // Modo --daemon: a janela só aparece no primeiro pedido do D-Bus.
    required property bool startHidden

    readonly property var folder: tabs.activeFolder
    property var activeView: null
    property string viewMode: ["grid", "list", "columns"].indexOf(initialView) >= 0 ? initialView : "grid"
    property bool detailsVisible: true
    property bool sidebarVisible: true
    property int zoom: 1
    // O tema para os delegates (lá dentro, `ui: ui` apontaria para a propriedade do próprio item).
    readonly property QtObject themeUi: ui

    width: 1100
    height: 660
    minimumWidth: 760
    minimumHeight: 440
    visible: !startHidden
    title: i18n.t("%1 — Vitral").arg(folder ? folder.title : "")
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint

    // --- Tema --------------------------------------------------------------------
    QtObject {
        id: ui
        readonly property var data: window.theme.data
        readonly property var geometry: data.geometry
        readonly property var typography: data.typography
        function color(name) {
            const value = data.colors[name];
            if (value === undefined)
                console.warn(i18n.t("token de cor desconhecido: %1").arg(name));
            return value;
        }
        function alpha(name, amount) {
            const c = Qt.color(color(name));
            return Qt.rgba(c.r, c.g, c.b, amount);
        }
        function surface(name, surfaceName) {
            return alpha(name, data.opacity[surfaceName]);
        }
        function glyph(id) {
            return data.glyphs[id] || "";
        }
    }

    readonly property bool maximized: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property int radius: maximized ? 0 : ui.geometry.radius_window

    function toggleMaximized() {
        if (maximized)
            showNormal();
        else
            showMaximized();
    }

    function focusView() {
        if (activeView)
            activeView.forceActiveFocus();
    }

    function zoomBy(step) {
        zoom = Math.max(0, Math.min(4, zoom + step));
    }

    // F2: um item abre o diálogo de nome; vários, o de renomear em lote.
    function startRename(row) {
        if (folder.isTrash)
            return;
        if (folder.selectedCount > 1) {
            batchDialog.urls = folder.selectedUrls();
            batchDialog.open();
            return;
        }
        if (row < 0)
            return;
        renameDialog.url = folder.urlAt(row);
        renameDialog.original = folder.nameAt(row);
        renameDialog.open();
    }

    function notify(text, isError) {
        toast.text = text;
        toast.isError = isError;
        toastTimer.restart();
    }

    // Copiar ou mover a seleção para o painel do outro lado (painel dividido).
    function toOtherPane(move) {
        const other = tabs.otherFolder();
        if (!other || folder.selectedCount === 0)
            return;
        if (move)
            operations.moveTo(folder.selectedUrls(), other.url);
        else
            operations.copyTo(folder.selectedUrls(), other.url);
    }

    onFolderChanged: Qt.callLater(focusView)

    // --- Moldura -----------------------------------------------------------------
    Rectangle {
        id: frame
        anchors.fill: parent
        radius: window.radius
        color: ui.surface("color.surface.window", "window")
        border.width: window.maximized ? 0 : ui.geometry.border_width
        border.color: ui.color("color.border.strong")
        clip: true

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: frame.border.width
            spacing: 0

            // Barra de título
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: ui.geometry.titlebar_height

                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton
                    onPressed: window.startSystemMove()
                    onDoubleClicked: window.toggleMaximized()
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    spacing: 10

                    Rectangle {
                        Layout.preferredWidth: 28
                        Layout.preferredHeight: 28
                        radius: ui.geometry.radius_medium
                        color: ui.color("color.surface.card_raised")
                        border.width: ui.geometry.border_width
                        border.color: ui.color("color.border.strong")
                        Glyph {
                            anchors.centerIn: parent
                            path: ui.glyph("folder")
                            color: ui.color("color.tint.cyan")
                            size: 16
                        }
                    }
                    Text {
                        text: "Vitral"
                        color: ui.color("color.text.primary")
                        font.family: ui.typography.ui_family
                        font.pointSize: ui.typography.ui_size_pt
                        font.weight: ui.typography.title_weight
                    }
                    Item { Layout.fillWidth: true }
                    IconButton {
                        ui: ui
                        glyph: "minimize"
                        tip: i18n.t("Minimizar")
                        onClicked: window.showMinimized()
                    }
                    IconButton {
                        ui: ui
                        glyph: window.maximized ? "restore" : "maximize"
                        tip: window.maximized ? i18n.t("Restaurar") : i18n.t("Maximizar")
                        onClicked: window.toggleMaximized()
                    }
                    IconButton {
                        ui: ui
                        glyph: "close"
                        tip: i18n.t("Fechar")
                        glyphColor: hovered ? ui.color("color.window_button.close") : ui.color("color.text.secondary")
                        onClicked: window.close()
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: ui.geometry.border_width
                color: ui.color("color.border.subtle")
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                Sidebar {
                    visible: window.sidebarVisible
                    Layout.preferredWidth: 210
                    Layout.fillHeight: true
                    ui: ui
                    folder: window.folder
                    places: window.places
                    operations: window.operations
                }

                Rectangle {
                    visible: window.sidebarVisible
                    Layout.fillHeight: true
                    Layout.preferredWidth: ui.geometry.border_width
                    color: ui.color("color.border.subtle")
                }

                // Coluna de conteúdo: barra de ferramentas, abas, painéis e detalhes, status.
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 52
                        Layout.leftMargin: 12
                        Layout.rightMargin: 12
                        spacing: 4

                        IconButton { ui: ui; glyph: "back"; tip: i18n.t("Voltar (Alt+←)"); enabled: folder.canBack; onClicked: folder.back() }
                        IconButton { ui: ui; glyph: "forward"; tip: i18n.t("Avançar (Alt+→)"); enabled: folder.canForward; onClicked: folder.forward() }
                        IconButton { ui: ui; glyph: "up"; tip: i18n.t("Subir (Alt+↑)"); enabled: folder.canUp; onClicked: folder.up() }

                        AddressBar {
                            id: address
                            Layout.leftMargin: 6
                            Layout.fillWidth: true
                            ui: ui
                            folder: window.folder
                            onFinished: window.focusView()
                        }

                        // Busca: digitar filtra a pasta; Enter busca também nas subpastas.
                        Rectangle {
                            Layout.leftMargin: 6
                            Layout.preferredWidth: 180
                            Layout.preferredHeight: ui.geometry.control_height
                            radius: ui.geometry.radius_medium
                            color: ui.alpha("color.surface.input", 0.6)
                            border.width: ui.geometry.border_width
                            border.color: search.activeFocus ? ui.color("color.state.focus") : ui.color("color.border.strong")
                            ToolTip.visible: search.activeFocus && search.text !== "" && !folder.isSearch
                            ToolTip.text: i18n.t("Enter: buscar também nas subpastas")
                            Glyph {
                                id: searchGlyph
                                anchors.left: parent.left
                                anchors.leftMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                path: ui.glyph("search")
                                color: ui.color("color.text.muted")
                                size: 14
                            }
                            TextInput {
                                id: search
                                anchors.left: searchGlyph.right
                                anchors.leftMargin: 6
                                anchors.right: parent.right
                                anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                clip: true
                                color: ui.color("color.text.primary")
                                selectionColor: ui.color("color.selection.background")
                                font.family: ui.typography.ui_family
                                font.pointSize: ui.typography.ui_size_pt
                                text: folder.isSearch && folder.query === "" ? folder.searchText : folder.query
                                onTextEdited: {
                                    if (!folder.isSearch)
                                        folder.query = text;
                                }
                                onAccepted: {
                                    folder.search(text, folder.searchContent);
                                    window.focusView();
                                }
                                Keys.onEscapePressed: {
                                    folder.query = "";
                                    window.focusView();
                                }
                                Keys.onDownPressed: window.focusView()
                                Text {
                                    visible: !search.text && !search.activeFocus
                                    text: i18n.t("Buscar...")
                                    color: ui.color("color.text.muted")
                                    font: search.font
                                }
                            }
                        }
                        Item { Layout.preferredWidth: 8 }
                        IconButton { ui: ui; glyph: "folder-new"; tip: i18n.t("Nova pasta (Ctrl+Shift+N)"); enabled: !folder.isTrash && !folder.isSearch; onClicked: operations.newFolder(folder.url) }
                        IconButton { ui: ui; glyph: "file-new"; tip: i18n.t("Novo arquivo"); enabled: !folder.isTrash && !folder.isSearch; onClicked: operations.newFile(folder.url) }
                        IconButton { ui: ui; glyph: "import"; tip: i18n.t("Copiar arquivos para cá"); enabled: !folder.isTrash && !folder.isSearch; onClicked: importDialog.open() }
                        IconButton {
                            id: sortButton
                            ui: ui
                            glyph: "sort"
                            tip: i18n.t("Ordenar")
                            onClicked: sortMenu.popup(sortButton, 0, sortButton.height + 4)
                        }
                        // Grade, lista e colunas, num grupo como na referência.
                        Rectangle {
                            Layout.preferredWidth: 3 * ui.geometry.control_height + 4
                            Layout.preferredHeight: ui.geometry.control_height
                            radius: ui.geometry.radius_small
                            color: ui.alpha("color.surface.input", 0.6)
                            Row {
                                anchors.centerIn: parent
                                IconButton {
                                    ui: ui
                                    glyph: "grid"
                                    tip: i18n.t("Grade (Ctrl+1)")
                                    active: window.viewMode === "grid"
                                    implicitWidth: ui.geometry.control_height
                                    implicitHeight: ui.geometry.control_height - 4
                                    onClicked: window.viewMode = "grid"
                                }
                                IconButton {
                                    ui: ui
                                    glyph: "list"
                                    tip: i18n.t("Lista (Ctrl+2)")
                                    active: window.viewMode === "list"
                                    implicitWidth: ui.geometry.control_height
                                    implicitHeight: ui.geometry.control_height - 4
                                    onClicked: window.viewMode = "list"
                                }
                                IconButton {
                                    ui: ui
                                    glyph: "columns"
                                    tip: i18n.t("Colunas (Ctrl+3)")
                                    active: window.viewMode === "columns"
                                    implicitWidth: ui.geometry.control_height
                                    implicitHeight: ui.geometry.control_height - 4
                                    onClicked: window.viewMode = "columns"
                                }
                            }
                        }
                        IconButton {
                            ui: ui
                            glyph: "split"
                            tip: tabs.split ? i18n.t("Fechar este painel (F3)") : i18n.t("Dividir (F3)")
                            active: tabs.split
                            onClicked: tabs.toggleSplit()
                        }
                        IconButton {
                            ui: ui
                            glyph: "panel"
                            tip: i18n.t("Painel de detalhes (F11)")
                            active: window.detailsVisible
                            onClicked: window.detailsVisible = !window.detailsVisible
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: ui.geometry.border_width
                        color: ui.color("color.border.subtle")
                    }

                    TabStrip {
                        visible: tabs.count > 1
                        Layout.fillWidth: true
                        ui: ui
                        tabs: window.tabs
                    }

                    // Busca nas subpastas: onde, por nome ou conteúdo, e sair.
                    Rectangle {
                        visible: folder.isSearch
                        Layout.fillWidth: true
                        Layout.preferredHeight: 40
                        color: ui.alpha("color.surface.active", 0.35)
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 16
                            anchors.rightMargin: 12
                            spacing: 8
                            Glyph {
                                path: ui.glyph("search")
                                color: ui.color("color.tint.cyan")
                                size: 14
                            }
                            Text {
                                Layout.fillWidth: true
                                text: (folder.loading ? i18n.t("Resultados em %1 — buscando...") : i18n.t("Resultados em %1")).arg(folder.shortLocation)
                                elide: Text.ElideMiddle
                                color: ui.color("color.text.secondary")
                                font.family: ui.typography.ui_family
                                font.pointSize: ui.typography.small_size_pt + 1
                            }
                            ActionButton {
                                ui: ui
                                text: i18n.t("Nomes")
                                role: folder.searchContent ? "neutral" : "accent"
                                implicitHeight: ui.geometry.control_height - 4
                                onClicked: folder.search(folder.searchText, false)
                            }
                            ActionButton {
                                ui: ui
                                text: i18n.t("Conteúdo")
                                role: folder.searchContent ? "accent" : "neutral"
                                implicitHeight: ui.geometry.control_height - 4
                                onClicked: folder.search(folder.searchText, true)
                            }
                            IconButton {
                                ui: ui
                                glyph: "close"
                                tip: i18n.t("Sair da busca")
                                onClicked: folder.up()
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 0

                        // Abas: cada uma com um ou dois painéis; só a atual aparece.
                        StackLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            currentIndex: tabs.current

                            Repeater {
                                model: window.tabs
                                delegate: SplitView {
                                    id: tabView
                                    required property var primary
                                    required property var secondary
                                    orientation: Qt.Horizontal
                                    handle: Rectangle {
                                        implicitWidth: 3
                                        color: SplitHandle.pressed || SplitHandle.hovered ? ui.color("color.state.focus") : ui.color("color.border.subtle")
                                    }

                                    FolderPane {
                                        id: firstPane
                                        SplitView.fillWidth: true
                                        SplitView.minimumWidth: 220
                                        ui: window.themeUi
                                        folder: tabView.primary
                                        tabs: window.tabs
                                        operations: window.operations
                                        viewMode: window.viewMode
                                        zoom: window.zoom
                                        showHeader: tabView.secondary !== null
                                        onZoomRequested: step => window.zoomBy(step)
                                        onActiveChanged: if (active) window.activeView = view
                                        onViewChanged: if (active) window.activeView = view
                                        Component.onCompleted: if (active) window.activeView = view
                                    }
                                    Loader {
                                        active: tabView.secondary !== null
                                        visible: active
                                        SplitView.preferredWidth: tabView.width / 2
                                        SplitView.minimumWidth: 220
                                        sourceComponent: FolderPane {
                                            ui: window.themeUi
                                            folder: tabView.secondary
                                            tabs: window.tabs
                                            operations: window.operations
                                            viewMode: window.viewMode
                                            zoom: window.zoom
                                            showHeader: true
                                            onZoomRequested: step => window.zoomBy(step)
                                            onActiveChanged: if (active) window.activeView = view
                                            onViewChanged: if (active) window.activeView = view
                                            Component.onCompleted: if (active) window.activeView = view
                                        }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            visible: window.detailsVisible
                            Layout.fillHeight: true
                            Layout.preferredWidth: ui.geometry.border_width
                            color: ui.color("color.border.subtle")
                        }

                        DetailsPanel {
                            visible: window.detailsVisible
                            Layout.preferredWidth: 250
                            Layout.fillHeight: true
                            ui: ui
                            folder: window.folder
                            places: window.places
                            operations: window.operations
                            onEmptyTrashRequested: emptyDialog.open()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: ui.geometry.border_width
                        color: ui.color("color.border.subtle")
                    }

                    // Barra de status: itens e seleção, ramo do Git, mensagens e zoom.
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 36
                        Layout.leftMargin: 16
                        Layout.rightMargin: 12
                        spacing: 10
                        Text {
                            text: folder.loading && !folder.isSearch ? i18n.t("Carregando...") : folder.statusText
                            color: ui.color("color.text.secondary")
                            font.family: ui.typography.ui_family
                            font.pointSize: ui.typography.small_size_pt + 1
                        }
                        Row {
                            visible: folder.branch !== ""
                            spacing: 4
                            Glyph {
                                anchors.verticalCenter: parent.verticalCenter
                                path: ui.glyph("branch")
                                color: ui.color("color.tint.violet")
                                size: 13
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: folder.branch
                                color: ui.color("color.text.secondary")
                                font.family: ui.typography.mono_family
                                font.pointSize: ui.typography.small_size_pt
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            id: toast
                            property bool isError: false
                            Layout.maximumWidth: 420
                            elide: Text.ElideRight
                            color: isError ? ui.color("color.state.negative") : ui.color("color.text.secondary")
                            font.family: ui.typography.ui_family
                            font.pointSize: ui.typography.small_size_pt + 1
                            Timer {
                                id: toastTimer
                                interval: 5000
                                onTriggered: toast.text = ""
                            }
                        }
                        // Zoom: cinco tamanhos (Ctrl+roda, Ctrl+= e Ctrl+-).
                        Row {
                            spacing: 3
                            ToolTip.visible: zoomHover.hovered
                            ToolTip.delay: 600
                            ToolTip.text: i18n.t("Tamanho dos ícones (Ctrl+roda)")
                            HoverHandler { id: zoomHover }
                            Repeater {
                                model: 5
                                delegate: Rectangle {
                                    required property int index
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 6 + index * 2
                                    height: width
                                    radius: 2
                                    color: index <= window.zoom ? ui.color("color.accent.base") : ui.color("color.surface.active")
                                    MouseArea {
                                        anchors.fill: parent
                                        anchors.margins: -3
                                        onClicked: window.zoom = parent.index
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Connections {
        target: window.operations
        function onMessage(text, isError) {
            window.notify(text, isError);
        }
        function onRenameRequested(row) {
            window.startRename(row);
        }
        function onDeleteRequested(urls) {
            deleteDialog.urls = urls;
            deleteDialog.open();
        }
        function onEmptyTrashRequested() {
            emptyDialog.open();
        }
    }
    Connections {
        target: window.folder
        function onRenameRequested(row) {
            window.startRename(row);
        }
    }
    Connections {
        target: window.places
        function onMessage(text, isError) {
            window.notify(text, isError);
        }
    }
    Connections {
        target: window.activeView
        function onPreviewRequested() {
            preview.open();
        }
    }

    // --- Bordas para redimensionar (a janela não tem a moldura do sistema) ---------
    Repeater {
        model: [
            { edges: Qt.LeftEdge, x: 0, y: 8, w: 6, h: -16, cursor: Qt.SizeHorCursor },
            { edges: Qt.RightEdge, x: -6, y: 8, w: 6, h: -16, cursor: Qt.SizeHorCursor },
            { edges: Qt.TopEdge, x: 8, y: 0, w: -16, h: 6, cursor: Qt.SizeVerCursor },
            { edges: Qt.BottomEdge, x: 8, y: -6, w: -16, h: 6, cursor: Qt.SizeVerCursor },
            { edges: Qt.LeftEdge | Qt.TopEdge, x: 0, y: 0, w: 8, h: 8, cursor: Qt.SizeFDiagCursor },
            { edges: Qt.RightEdge | Qt.BottomEdge, x: -8, y: -8, w: 8, h: 8, cursor: Qt.SizeFDiagCursor },
            { edges: Qt.RightEdge | Qt.TopEdge, x: -8, y: 0, w: 8, h: 8, cursor: Qt.SizeBDiagCursor },
            { edges: Qt.LeftEdge | Qt.BottomEdge, x: 0, y: -8, w: 8, h: 8, cursor: Qt.SizeBDiagCursor }
        ]
        delegate: MouseArea {
            required property var modelData
            enabled: !window.maximized
            x: modelData.x < 0 ? window.width + modelData.x : modelData.x
            y: modelData.y < 0 ? window.height + modelData.y : modelData.y
            width: modelData.w <= 0 ? window.width + modelData.w : modelData.w
            height: modelData.h <= 0 ? window.height + modelData.h : modelData.h
            cursorShape: modelData.cursor
            onPressed: window.startSystemResize(modelData.edges)
        }
    }

    // --- Menus e diálogos ------------------------------------------------------------
    ThemedMenu {
        id: sortMenu
        ui: ui
        function label(key, text) {
            return text + (folder.sortKey === key ? (folder.sortDescending ? "  ↓" : "  ↑") : "");
        }
        Action { text: sortMenu.label("name", i18n.t("Nome")); onTriggered: folder.setSort("name") }
        Action { text: sortMenu.label("size", i18n.t("Tamanho")); onTriggered: folder.setSort("size") }
        Action { text: sortMenu.label("modified", i18n.t("Modificado")); onTriggered: folder.setSort("modified") }
        Action { text: sortMenu.label("kind", i18n.t("Tipo")); onTriggered: folder.setSort("kind") }
        Action { text: folder.showHidden ? i18n.t("Esconder ocultos (Ctrl+H)") : i18n.t("Mostrar ocultos (Ctrl+H)"); onTriggered: folder.toggleHidden() }
    }

    FileDialog {
        id: importDialog
        title: i18n.t("Copiar arquivos para %1").arg(folder.title)
        fileMode: FileDialog.OpenFiles
        onAccepted: operations.copyTo(selectedFiles, folder.url)
    }

    QuickPreview {
        id: preview
        ui: ui
        folder: window.folder
        operations: window.operations
        onClosed: window.focusView()
        onStepRequested: step => {
            if (window.activeView)
                window.activeView.stepSelection(step);
        }
    }

    BatchRenameDialog {
        id: batchDialog
        ui: ui
        operations: window.operations
        anchors.centerIn: parent
        onClosed: window.focusView()
    }

    ThemedDialog {
        id: renameDialog
        property url url
        property string original: ""
        ui: ui
        title: i18n.t("Renomear")
        acceptText: i18n.t("Renomear")
        anchors.centerIn: parent
        onOpened: {
            nameField.text = original;
            nameField.forceActiveFocus();
            const dot = original.lastIndexOf(".");
            nameField.select(0, dot > 0 ? dot : original.length);
        }
        onClosed: window.focusView()
        onAccepted: operations.rename(url, nameField.text)
        TextField {
            id: nameField
            width: 340
            color: ui.color("color.text.primary")
            selectionColor: ui.color("color.selection.background")
            selectedTextColor: ui.color("color.text.on_selection")
            font.family: ui.typography.ui_family
            font.pointSize: ui.typography.ui_size_pt
            background: Rectangle {
                radius: ui.geometry.radius_small
                color: ui.color("color.surface.input")
                border.width: ui.geometry.border_width
                border.color: nameField.activeFocus ? ui.color("color.state.focus") : ui.color("color.border.strong")
            }
            onAccepted: renameDialog.accept()
        }
    }

    ThemedDialog {
        id: deleteDialog
        property var urls: []
        ui: ui
        title: i18n.t("Excluir permanentemente?")
        acceptText: i18n.t("Excluir")
        destructive: true
        anchors.centerIn: parent
        onClosed: window.focusView()
        onAccepted: operations.deletePermanently(urls)
        Text {
            width: 340
            wrapMode: Text.WordWrap
            text: deleteDialog.urls.length === 1 ? i18n.t("O item será apagado sem passar pela lixeira. Não dá para desfazer.")
                : i18n.t("Os %1 itens serão apagados sem passar pela lixeira. Não dá para desfazer.").arg(deleteDialog.urls.length)
            color: ui.color("color.text.secondary")
            font.family: ui.typography.ui_family
            font.pointSize: ui.typography.ui_size_pt
        }
    }

    ThemedDialog {
        id: emptyDialog
        ui: ui
        title: i18n.t("Esvaziar a lixeira?")
        acceptText: i18n.t("Esvaziar")
        destructive: true
        anchors.centerIn: parent
        onClosed: window.focusView()
        onAccepted: operations.emptyTrash()
        Text {
            width: 340
            wrapMode: Text.WordWrap
            text: places.trashCount === 1 ? i18n.t("O item da lixeira será apagado de vez. Não dá para desfazer.")
                : i18n.t("Os %1 itens da lixeira serão apagados de vez. Não dá para desfazer.").arg(places.trashCount)
            color: ui.color("color.text.secondary")
            font.family: ui.typography.ui_family
            font.pointSize: ui.typography.ui_size_pt
        }
    }

    // --- Atalhos (os do Dolphin, mais os de abas de navegador) ----------------------
    readonly property bool typing: search.activeFocus || address.editing || renameDialog.opened || batchDialog.opened
    Shortcut { sequences: [StandardKey.Copy]; enabled: !window.typing; onActivated: operations.copy(folder.selectedUrls()) }
    Shortcut { sequences: [StandardKey.Cut]; enabled: !window.typing; onActivated: operations.cut(folder.selectedUrls()) }
    Shortcut { sequences: [StandardKey.Paste]; enabled: !window.typing && !folder.isTrash && !folder.isSearch; onActivated: operations.paste(folder.url) }
    Shortcut { sequences: [StandardKey.Undo]; enabled: !window.typing; onActivated: operations.undo() }
    Shortcut { sequences: [StandardKey.SelectAll]; enabled: !window.typing; onActivated: folder.selectAll() }
    Shortcut { sequence: "Ctrl+Shift+A"; enabled: !window.typing; onActivated: folder.invertSelection() }
    Shortcut { sequence: "F2"; onActivated: window.startRename(folder.currentRow) }
    Shortcut { sequence: "Del"; enabled: !window.typing; onActivated: folder.isTrash ? (deleteDialog.urls = folder.selectedUrls(), deleteDialog.open()) : operations.trash(folder.selectedUrls()) }
    Shortcut { sequence: "Shift+Del"; enabled: !window.typing && folder.selectedCount > 0; onActivated: { deleteDialog.urls = folder.selectedUrls(); deleteDialog.open(); } }
    Shortcut { sequence: "Ctrl+H"; onActivated: folder.toggleHidden() }
    Shortcut { sequences: [StandardKey.Find]; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: ["Ctrl+L", "F6"]; onActivated: address.edit() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: folder.reload() }
    Shortcut { sequences: ["Alt+Left", "Backspace"]; enabled: !window.typing; onActivated: folder.back() }
    Shortcut { sequence: "Alt+Right"; onActivated: folder.forward() }
    Shortcut { sequence: "Alt+Up"; onActivated: folder.up() }
    Shortcut { sequence: "Alt+Home"; onActivated: folder.goHome() }
    Shortcut { sequence: "Ctrl+Shift+N"; enabled: !folder.isTrash && !folder.isSearch; onActivated: operations.newFolder(folder.url) }
    Shortcut { sequence: "Alt+Return"; onActivated: operations.properties(folder.selectedCount > 0 ? folder.selectedUrls() : [folder.searchRoot]) }
    Shortcut { sequence: "Shift+F4"; onActivated: operations.openTerminal(folder.searchRoot) }
    Shortcut { sequence: "Ctrl+1"; onActivated: window.viewMode = "grid" }
    Shortcut { sequence: "Ctrl+2"; onActivated: window.viewMode = "list" }
    Shortcut { sequence: "Ctrl+3"; onActivated: window.viewMode = "columns" }
    Shortcut { sequences: ["Ctrl++", "Ctrl+="]; onActivated: window.zoomBy(1) }
    Shortcut { sequence: "Ctrl+-"; onActivated: window.zoomBy(-1) }
    Shortcut { sequence: "Ctrl+0"; onActivated: window.zoom = 1 }
    Shortcut { sequence: "F3"; onActivated: tabs.toggleSplit() }
    Shortcut { sequence: "Shift+F5"; enabled: tabs.split; onActivated: window.toOtherPane(false) }
    Shortcut { sequence: "Shift+F6"; enabled: tabs.split; onActivated: window.toOtherPane(true) }
    Shortcut { sequence: "F9"; onActivated: window.sidebarVisible = !window.sidebarVisible }
    Shortcut { sequence: "F11"; onActivated: window.detailsVisible = !window.detailsVisible }
    Shortcut { sequence: "Ctrl+T"; onActivated: tabs.openTab(folder.searchRoot, true) }
    Shortcut { sequence: "Ctrl+W"; onActivated: tabs.closeTab(tabs.current) }
    Shortcut { sequence: "Ctrl+Shift+T"; enabled: tabs.canReopen; onActivated: tabs.reopenClosed() }
    Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; onActivated: tabs.next() }
    Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+PgUp"]; onActivated: tabs.previous() }
    Shortcut { sequence: "Ctrl+Shift+PgDown"; onActivated: tabs.moveTab(tabs.current, tabs.current + 1) }
    Shortcut { sequence: "Ctrl+Shift+PgUp"; onActivated: tabs.moveTab(tabs.current, tabs.current - 1) }
    Repeater {
        model: 9
        delegate: Item {
            required property int index
            Shortcut { sequence: "Alt+" + (index + 1); onActivated: tabs.current = index < 8 ? index : tabs.count - 1 }
        }
    }
    Shortcut { sequences: [StandardKey.Quit]; onActivated: window.close() }

    Component.onCompleted: focusView()
}
