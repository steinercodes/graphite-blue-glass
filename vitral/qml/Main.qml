// Vitral (ADR 0014): janela sem moldura do sistema, como na referência 2.
// Cores, raios, fontes e símbolos vêm de `theme.data` (build/<modo>/vitral/theme.json).
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: window
    required property var theme
    required property var folder
    required property var places
    required property var operations
    required property string initialView

    property string viewMode: initialView === "list" ? "list" : "grid"
    property bool detailsVisible: true

    width: 1100
    height: 660
    minimumWidth: 760
    minimumHeight: 440
    visible: true
    title: folder.title + " — Vitral"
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
                console.warn("token de cor desconhecido:", name);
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

    function startRename(row) {
        if (row < 0 || folder.isTrash)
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
                        tip: "Minimizar"
                        onClicked: window.showMinimized()
                    }
                    IconButton {
                        ui: ui
                        glyph: window.maximized ? "restore" : "maximize"
                        tip: window.maximized ? "Restaurar" : "Maximizar"
                        onClicked: window.toggleMaximized()
                    }
                    IconButton {
                        ui: ui
                        glyph: "close"
                        tip: "Fechar"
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
                    Layout.preferredWidth: 210
                    Layout.fillHeight: true
                    ui: ui
                    folder: window.folder
                    places: window.places
                    operations: window.operations
                }

                Rectangle {
                    Layout.fillHeight: true
                    Layout.preferredWidth: ui.geometry.border_width
                    color: ui.color("color.border.subtle")
                }

                // Coluna de conteúdo: barra de ferramentas, arquivos e detalhes, barra de status.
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

                        IconButton { ui: ui; glyph: "back"; tip: "Voltar (Alt+←)"; enabled: folder.canBack; onClicked: folder.back() }
                        IconButton { ui: ui; glyph: "forward"; tip: "Avançar (Alt+→)"; enabled: folder.canForward; onClicked: folder.forward() }
                        IconButton { ui: ui; glyph: "up"; tip: "Subir (Alt+↑)"; enabled: folder.canUp; onClicked: folder.up() }
                        Text {
                            Layout.leftMargin: 12
                            Layout.fillWidth: true
                            text: folder.title
                            elide: Text.ElideRight
                            color: ui.color("color.text.primary")
                            font.family: ui.typography.ui_family
                            font.pointSize: ui.typography.ui_size_pt
                            font.weight: Font.DemiBold
                            ToolTip.visible: titleArea.containsMouse
                            ToolTip.delay: 600
                            ToolTip.text: folder.location
                            MouseArea {
                                id: titleArea
                                anchors.fill: parent
                                hoverEnabled: true
                                acceptedButtons: Qt.NoButton
                            }
                        }

                        // Busca na pasta atual
                        Rectangle {
                            Layout.preferredWidth: 180
                            Layout.preferredHeight: ui.geometry.control_height
                            radius: ui.geometry.radius_medium
                            color: ui.alpha("color.surface.input", 0.6)
                            border.width: ui.geometry.border_width
                            border.color: search.activeFocus ? ui.color("color.state.focus") : ui.color("color.border.strong")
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
                                text: folder.query
                                onTextEdited: folder.query = text
                                Keys.onEscapePressed: {
                                    folder.query = "";
                                    view.forceActiveFocus();
                                }
                                Keys.onDownPressed: view.forceActiveFocus()
                                Text {
                                    visible: !search.text && !search.activeFocus
                                    text: "Buscar..."
                                    color: ui.color("color.text.muted")
                                    font: search.font
                                }
                            }
                        }
                        Item { Layout.preferredWidth: 8 }
                        IconButton { ui: ui; glyph: "folder-new"; tip: "Nova pasta (Ctrl+Shift+N)"; enabled: !folder.isTrash; onClicked: operations.newFolder(folder.url) }
                        IconButton { ui: ui; glyph: "file-new"; tip: "Novo arquivo"; enabled: !folder.isTrash; onClicked: operations.newFile(folder.url) }
                        IconButton { ui: ui; glyph: "import"; tip: "Copiar arquivos para cá"; enabled: !folder.isTrash; onClicked: importDialog.open() }
                        IconButton {
                            id: sortButton
                            ui: ui
                            glyph: "sort"
                            tip: "Ordenar"
                            onClicked: sortMenu.popup(sortButton, 0, sortButton.height + 4)
                        }
                        // Grade e lista, num par como na referência.
                        Rectangle {
                            Layout.preferredWidth: 2 * ui.geometry.control_height + 4
                            Layout.preferredHeight: ui.geometry.control_height
                            radius: ui.geometry.radius_small
                            color: ui.alpha("color.surface.input", 0.6)
                            Row {
                                anchors.centerIn: parent
                                IconButton {
                                    ui: ui
                                    glyph: "grid"
                                    tip: "Grade (Ctrl+1)"
                                    active: window.viewMode === "grid"
                                    implicitWidth: ui.geometry.control_height
                                    implicitHeight: ui.geometry.control_height - 4
                                    onClicked: window.viewMode = "grid"
                                }
                                IconButton {
                                    ui: ui
                                    glyph: "list"
                                    tip: "Lista (Ctrl+2)"
                                    active: window.viewMode === "list"
                                    implicitWidth: ui.geometry.control_height
                                    implicitHeight: ui.geometry.control_height - 4
                                    onClicked: window.viewMode = "list"
                                }
                            }
                        }
                        IconButton {
                            ui: ui
                            glyph: "panel"
                            tip: "Painel de detalhes (F11)"
                            active: window.detailsVisible
                            onClicked: window.detailsVisible = !window.detailsVisible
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

                        // Área de arquivos
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            color: ui.surface("color.surface.view", "view")

                            FileView {
                                id: view
                                anchors.fill: parent
                                ui: ui
                                folder: window.folder
                                operations: window.operations
                                viewMode: window.viewMode
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: view.count === 0 && !folder.loading
                                width: parent.width - 48
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                text: folder.error !== "" ? folder.error
                                    : folder.query !== "" ? "Nada encontrado para “" + folder.query + "”"
                                    : folder.isTrash ? "A lixeira está vazia" : "Pasta vazia"
                                color: folder.error !== "" ? ui.color("color.state.negative") : ui.color("color.text.muted")
                                font.family: ui.typography.ui_family
                                font.pointSize: ui.typography.ui_size_pt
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

                    // Barra de status, com as mensagens das operações à direita.
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 36
                        Layout.leftMargin: 16
                        Layout.rightMargin: 16
                        Text {
                            text: folder.loading ? "Carregando..." : folder.statusText
                            color: ui.color("color.text.secondary")
                            font.family: ui.typography.ui_family
                            font.pointSize: ui.typography.small_size_pt + 1
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            id: toast
                            property bool isError: false
                            Layout.maximumWidth: 460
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
        Action { text: sortMenu.label("name", "Nome"); onTriggered: folder.setSort("name") }
        Action { text: sortMenu.label("size", "Tamanho"); onTriggered: folder.setSort("size") }
        Action { text: sortMenu.label("modified", "Modificado"); onTriggered: folder.setSort("modified") }
        Action { text: sortMenu.label("kind", "Tipo"); onTriggered: folder.setSort("kind") }
        Action { text: (folder.showHidden ? "Esconder" : "Mostrar") + " ocultos (Ctrl+H)"; onTriggered: folder.toggleHidden() }
    }

    FileDialog {
        id: importDialog
        title: "Copiar arquivos para " + folder.title
        fileMode: FileDialog.OpenFiles
        onAccepted: operations.copyTo(selectedFiles, folder.url)
    }

    ThemedDialog {
        id: renameDialog
        property url url
        property string original: ""
        ui: ui
        title: "Renomear"
        acceptText: "Renomear"
        anchors.centerIn: parent
        onOpened: {
            nameField.text = original;
            nameField.forceActiveFocus();
            const dot = original.lastIndexOf(".");
            nameField.select(0, dot > 0 ? dot : original.length);
        }
        onClosed: view.forceActiveFocus()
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
        title: "Excluir permanentemente?"
        acceptText: "Excluir"
        destructive: true
        anchors.centerIn: parent
        onClosed: view.forceActiveFocus()
        onAccepted: operations.deletePermanently(urls)
        Text {
            width: 340
            wrapMode: Text.WordWrap
            text: (deleteDialog.urls.length === 1 ? "O item será apagado" : "Os " + deleteDialog.urls.length + " itens serão apagados")
                + " sem passar pela lixeira. Não dá para desfazer."
            color: ui.color("color.text.secondary")
            font.family: ui.typography.ui_family
            font.pointSize: ui.typography.ui_size_pt
        }
    }

    ThemedDialog {
        id: emptyDialog
        ui: ui
        title: "Esvaziar a lixeira?"
        acceptText: "Esvaziar"
        destructive: true
        anchors.centerIn: parent
        onClosed: view.forceActiveFocus()
        onAccepted: operations.emptyTrash()
        Text {
            width: 340
            wrapMode: Text.WordWrap
            text: (places.trashCount === 1 ? "O item da lixeira será apagado" : "Os " + places.trashCount + " itens da lixeira serão apagados")
                + " de vez. Não dá para desfazer."
            color: ui.color("color.text.secondary")
            font.family: ui.typography.ui_family
            font.pointSize: ui.typography.ui_size_pt
        }
    }

    // --- Atalhos (os mesmos do Dolphin) --------------------------------------------
    readonly property bool typing: search.activeFocus || renameDialog.opened
    Shortcut { sequences: [StandardKey.Copy]; enabled: !window.typing; onActivated: operations.copy(folder.selectedUrls()) }
    Shortcut { sequences: [StandardKey.Cut]; enabled: !window.typing; onActivated: operations.cut(folder.selectedUrls()) }
    Shortcut { sequences: [StandardKey.Paste]; enabled: !window.typing && !folder.isTrash; onActivated: operations.paste(folder.url) }
    Shortcut { sequences: [StandardKey.Undo]; enabled: !window.typing; onActivated: operations.undo() }
    Shortcut { sequences: [StandardKey.SelectAll]; enabled: !window.typing; onActivated: folder.selectAll() }
    Shortcut { sequence: "Ctrl+Shift+A"; enabled: !window.typing; onActivated: folder.invertSelection() }
    Shortcut { sequence: "F2"; onActivated: window.startRename(folder.currentRow) }
    Shortcut { sequence: "Del"; enabled: !window.typing; onActivated: folder.isTrash ? (deleteDialog.urls = folder.selectedUrls(), deleteDialog.open()) : operations.trash(folder.selectedUrls()) }
    Shortcut { sequence: "Shift+Del"; enabled: !window.typing && folder.selectedCount > 0; onActivated: { deleteDialog.urls = folder.selectedUrls(); deleteDialog.open(); } }
    Shortcut { sequence: "Ctrl+H"; onActivated: folder.toggleHidden() }
    Shortcut { sequences: [StandardKey.Find, "Ctrl+L"]; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: folder.reload() }
    Shortcut { sequences: ["Alt+Left", "Backspace"]; enabled: !window.typing; onActivated: folder.back() }
    Shortcut { sequence: "Alt+Right"; onActivated: folder.forward() }
    Shortcut { sequence: "Alt+Up"; onActivated: folder.up() }
    Shortcut { sequence: "Alt+Home"; onActivated: folder.goHome() }
    Shortcut { sequence: "Ctrl+Shift+N"; enabled: !folder.isTrash; onActivated: operations.newFolder(folder.url) }
    Shortcut { sequence: "Alt+Return"; onActivated: operations.properties(folder.selectedCount > 0 ? folder.selectedUrls() : [folder.url]) }
    Shortcut { sequence: "Shift+F4"; onActivated: operations.openTerminal(folder.url) }
    Shortcut { sequence: "Ctrl+1"; onActivated: window.viewMode = "grid" }
    Shortcut { sequence: "Ctrl+2"; onActivated: window.viewMode = "list" }
    Shortcut { sequence: "F11"; onActivated: window.detailsVisible = !window.detailsVisible }
    Shortcut { sequences: [StandardKey.Quit, "Ctrl+W"]; onActivated: window.close() }

    Component.onCompleted: view.forceActiveFocus()
}
