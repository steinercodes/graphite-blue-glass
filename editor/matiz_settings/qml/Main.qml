pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.graphiteblue.settings

// Janela das Configurações do Matiz (ADR 0020): barra de título e lateral próprias; à direita, a
// página escolhida (do Matiz, uma categoria dos módulos do KDE, a busca ou um módulo aberto).
ApplicationWindow {
    id: window

    required property var settings
    // O editor de temas (matiz_editor.bridge): páginas Aparência, Editor do tema e Aplicar.
    required property var editor
    required property string initialPage
    required property string initialModule

    // Uma das páginas do Matiz ("appearance", "editor", "apply", "about"), "category:<id>", "search"
    // ou "module".
    readonly property var matizPages: ["appearance", "wallpaper", "dock", "shortcuts", "editor", "apply", "about",
        "sound", "network", "bluetooth", "display", "nightlight", "power", "notifications"]
    // Páginas que editam o tema, com o rodapé de salvar, e a ação que "Salvar e aplicar" pede em cada uma.
    readonly property var editPages: ({ appearance: "theme", editor: "theme", dock: "layout" })
    readonly property string applyKey: editPages[page] || ""
    property string page: initialPage === "" ? "appearance"
        : matizPages.indexOf(initialPage) >= 0 ? initialPage : "category:" + initialPage
    // Muda a cada edição: as linhas dos tokens releem o valor.
    property int revision: 0
    property bool noticeIsError: false
    // Depois de salvar pelo rodapé, pedir o plano de aplicação.
    property bool applyAfterSave: false
    property var openModule: null
    // De onde o módulo foi aberto, para o botão de voltar.
    property string returnPage: ""
    property string searchText: ""
    property string notice: ""
    readonly property bool maximized: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property int radius: maximized ? 0 : ui.geometry.radius_window

    width: 1180
    height: 760
    minimumWidth: 860
    minimumHeight: 560
    visible: true
    title: i18n.t("Configurações")
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint

    // O sistema para as páginas Som, Rede, Bluetooth, Tela e brilho, Luz noturna, Energia e
    // Notificações, criado na primeira vez que uma delas abre e mantido depois (as fontes do Plasma
    // demoram a ler o estado). Sem os módulos do Plasma, `item` fica nulo e as páginas avisam.
    Loader {
        id: systemState
        active: false
        source: "SystemState.qml"
    }
    readonly property var systemPages: ["sound", "network", "bluetooth", "display", "nightlight", "power", "notifications"]
    onPageChanged: if (systemPages.indexOf(page) >= 0) systemState.active = true

    Ui {
        id: ui
        data: window.settings.theme
    }

    function toggleMaximized() {
        if (window.maximized)
            window.showNormal();
        else
            window.showMaximized();
    }
    function updateBlur() {
        WindowEffects.setBlur(window, ui.glass && window.settings.theme.blur === true, window.radius);
    }
    function sectionOf(id) {
        return window.settings.sections.find(section => section.id === id) ?? null;
    }
    function choose(module) {
        if (module.kind === "widgets") {
            window.settings.openExternal(module.id);
            return;
        }
        window.returnPage = window.page === "module" ? window.returnPage : window.page;
        window.openModule = module;
        window.page = "module";
    }
    function goBack() {
        window.page = window.returnPage !== "" ? window.returnPage : "appearance";
        window.openModule = null;
    }
    // Um módulo pedido de fora (barra, lançador, linha de comando): a categoria dele fica marcada na
    // lateral, e o Voltar leva a ela.
    function openRequestedModule(id) {
        const section = window.settings.sections.find(
            section => section.groups.some(group => group.modules.some(module => module.id === id)));
        // A página antes, e só depois o módulo nulo: a página do módulo ainda o leria.
        if (section) {
            window.page = "category:" + section.id;
            window.openModule = null;
        }
        window.openModuleById(id);
    }
    function openModuleById(id) {
        const module = window.settings.module(id);
        if (module.id !== undefined)
            window.choose(module);
    }
    function requestSave(apply) {
        window.applyAfterSave = apply;
        saveDialog.open();
    }
    function saveNow() {
        if (window.editor.dirty && !window.editor.save())
            return;
        if (!window.applyAfterSave)
            return;
        // O modo do desktop; numa instalação nova, o Glass.
        window.editor.prepare(window.applyKey || "theme", "apply",
                              window.editor.installedMode !== "" ? window.editor.installedMode : "glass");
    }

    onWidthChanged: updateBlur()
    onHeightChanged: updateBlur()
    onVisibilityChanged: updateBlur()
    Component.onCompleted: {
        updateBlur();
        if (window.systemPages.indexOf(window.page) >= 0)
            systemState.active = true;
        if (window.initialModule !== "")
            window.openRequestedModule(window.initialModule);
    }
    Connections {
        target: window.settings
        // A barra ou o lançador pediram uma página com o app aberto: vai a ela e vem para a frente.
        function onOpenRequested(page, module, token) {
            if (module !== "") {
                window.openRequestedModule(module);
            } else if (page !== "") {
                window.page = window.matizPages.indexOf(page) >= 0 ? page : "category:" + page;
                window.openModule = null;
            }
            WindowEffects.activate(window, token);
        }
        function onThemeChanged() {
            window.updateBlur();
        }
        function onMessage(text, isError) {
            window.notice = text;
            window.noticeIsError = isError;
        }
    }
    Connections {
        target: window.editor
        function onChanged() {
            window.revision++;
        }
        function onMessage(text, isError) {
            window.notice = text;
            window.noticeIsError = isError;
        }
        function onThemeSwitched() {
            // Um tema derivado pode ter outras cores: a página relê a lista de tokens.
            content.active = false;
            content.active = true;
        }
        function onPlanReady(title, plan, needsPassword) {
            planDialog.title = title;
            planDialog.plan = plan;
            planDialog.text = needsPassword
                ? i18n.t("Depois de Aplicar, o sistema pede a senha de administrador; nada muda se ela for cancelada.")
                : i18n.t("O instalador faz backup do que troca.");
            planDialog.open();
        }
    }
    // Um aviso que não é erro some sozinho; o de erro fica até ser fechado.
    Timer {
        id: noticeTimer
        interval: 6000
        onTriggered: if (!window.noticeIsError) window.notice = ""
    }
    onNoticeChanged: if (notice !== "") noticeTimer.restart()
    Shortcut {
        sequences: [StandardKey.Undo]
        enabled: window.editor.canUndo && !window.editor.readOnly
        onActivated: window.editor.undo()
    }
    Shortcut {
        sequences: [StandardKey.Redo]
        enabled: window.editor.canRedo && !window.editor.readOnly
        onActivated: window.editor.redo()
    }
    Shortcut {
        sequences: [StandardKey.Save]
        enabled: window.editor.dirty && !window.editor.readOnly
        onActivated: window.requestSave(false)
    }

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

            // --- Barra de título ------------------------------------------------------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: ui.geometry.titlebar_height + 8

                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton
                    onPressed: window.startSystemMove()
                    onDoubleClicked: window.toggleMaximized()
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 12
                    spacing: 12

                    Rectangle {
                        Layout.preferredWidth: 30
                        Layout.preferredHeight: 30
                        radius: ui.geometry.radius_medium
                        color: ui.color("color.surface.card_raised")
                        border.width: ui.geometry.border_width
                        border.color: ui.color("color.border.strong")
                        Glyph {
                            anchors.centerIn: parent
                            path: ui.glyph("settings")
                            color: ui.color("color.text.primary")
                            size: 16
                        }
                    }
                    Text {
                        text: i18n.t("Configurações")
                        color: ui.color("color.text.primary")
                        font.family: ui.typography.ui_family
                        font.pointSize: ui.typography.ui_size_pt + 1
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
                        tip: window.maximized ? i18n.t("Restaurar tamanho") : i18n.t("Maximizar")
                        onClicked: window.toggleMaximized()
                    }
                    IconButton {
                        ui: ui
                        glyph: "close"
                        tip: i18n.t("Fechar")
                        onClicked: window.close()
                    }
                }
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: ui.geometry.border_width
                    color: ui.color("color.border.subtle")
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                // --- Barra lateral ----------------------------------------------------
                Rectangle {
                    Layout.preferredWidth: 252
                    Layout.fillHeight: true
                    color: ui.surface("color.surface.window_alt", "sidebar")

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 4

                        TextField {
                            id: search
                            Layout.fillWidth: true
                            Layout.bottomMargin: 8
                            placeholderText: i18n.t("Buscar configurações")
                            color: ui.color("color.text.primary")
                            placeholderTextColor: ui.color("color.text.muted")
                            font.family: ui.typography.ui_family
                            font.pointSize: ui.typography.ui_size_pt
                            leftPadding: 32
                            background: Rectangle {
                                implicitHeight: ui.geometry.control_height + 6
                                radius: ui.geometry.radius_medium
                                color: ui.color("color.surface.input")
                                border.width: search.activeFocus ? 2 : ui.geometry.border_width
                                border.color: search.activeFocus ? ui.color("color.state.focus") : ui.color("color.border.subtle")
                                Glyph {
                                    anchors.left: parent.left
                                    anchors.leftMargin: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    path: ui.glyph("search")
                                    color: ui.color("color.text.muted")
                                    size: 15
                                }
                            }
                            onTextChanged: {
                                window.searchText = text;
                                if (text.trim() !== "")
                                    window.page = "search";
                                else if (window.page === "search")
                                    window.page = "appearance";
                            }
                            Keys.onEscapePressed: text = ""
                        }

                        ScrollView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentWidth: availableWidth
                            clip: true

                            ColumnLayout {
                                // Espaço para a barra de rolagem não cobrir os itens.
                                width: parent.width - 12
                                spacing: 2

                                SectionLabel { text: "Matiz" }
                                Repeater {
                                    model: [
                                        { key: "appearance", glyph: "appearance", text: i18n.t("Aparência") },
                                        { key: "wallpaper", glyph: "wallpaper", text: i18n.t("Papel de parede") },
                                        { key: "dock", glyph: "dock", text: i18n.t("Dock e widgets") },
                                        { key: "shortcuts", glyph: "keyboard", text: i18n.t("Atalhos") },
                                        { key: "editor", glyph: "brush", text: i18n.t("Editor do tema") },
                                        { key: "apply", glyph: "upload", text: i18n.t("Aplicar no desktop") },
                                        { key: "about", glyph: "info", text: i18n.t("Sobre") }
                                    ]
                                    delegate: NavItem {
                                        required property var modelData
                                        ui: ui
                                        Layout.fillWidth: true
                                        glyph: modelData.glyph
                                        text: modelData.text
                                        selected: window.page === modelData.key
                                                  || (window.page === "module" && window.returnPage === modelData.key)
                                        onClicked: window.page = modelData.key
                                    }
                                }
                                SectionLabel {
                                    text: i18n.t("Computador")
                                    Layout.topMargin: 10
                                }
                                Repeater {
                                    // Os símbolos das configurações rápidas da barra (o Glyph do widget).
                                    model: [
                                        { key: "sound", glyph: "volume-high", text: i18n.t("Som") },
                                        { key: "network", glyph: "wifi", text: i18n.t("Rede") },
                                        { key: "bluetooth", glyph: "bluetooth", text: i18n.t("Bluetooth") },
                                        { key: "display", glyph: "sun", text: i18n.t("Tela e brilho") },
                                        { key: "nightlight", glyph: "moon", text: i18n.t("Luz noturna") },
                                        { key: "power", glyph: "bolt", text: i18n.t("Energia") },
                                        { key: "notifications", glyph: "bell", text: i18n.t("Notificações") }
                                    ]
                                    delegate: NavItem {
                                        required property var modelData
                                        ui: ui
                                        Layout.fillWidth: true
                                        quickGlyph: modelData.glyph
                                        text: modelData.text
                                        selected: window.page === modelData.key
                                                  || (window.page === "module" && window.returnPage === modelData.key)
                                        onClicked: window.page = modelData.key
                                    }
                                }
                                SectionLabel {
                                    text: i18n.t("Sistema")
                                    Layout.topMargin: 10
                                }
                                Repeater {
                                    model: window.settings.sections
                                    delegate: NavItem {
                                        required property var modelData
                                        ui: ui
                                        Layout.fillWidth: true
                                        glyph: modelData.glyph
                                        text: modelData.name
                                        selected: window.page === "category:" + modelData.id
                                                  || (window.page === "module" && window.returnPage === "category:" + modelData.id)
                                        onClicked: window.page = "category:" + modelData.id
                                    }
                                }
                            }
                        }
                        NavItem {
                            ui: ui
                            Layout.fillWidth: true
                            glyph: "reset"
                            text: i18n.t("Restaurar padrões")
                            enabled: !window.editor.readOnly
                            onClicked: resetDialog.open()
                        }
                    }
                    Rectangle {
                        anchors.right: parent.right
                        width: ui.geometry.border_width
                        height: parent.height
                        color: ui.color("color.border.subtle")
                    }
                }

                // --- Página -----------------------------------------------------------
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 24
                        spacing: 12

                        Loader {
                            id: content
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            sourceComponent: window.page === "appearance" ? appearancePage
                                           : window.page === "wallpaper" ? wallpaperPage
                                           : window.page === "dock" ? dockPage
                                           : window.page === "shortcuts" ? shortcutsPage
                                           : window.page === "editor" ? editorPage
                                           : window.page === "apply" ? applyPage
                                           : window.page === "about" ? aboutPage
                                           : window.page === "sound" ? soundPage
                                           : window.page === "network" ? networkPage
                                           : window.page === "bluetooth" ? bluetoothPage
                                           : window.page === "display" ? displayPage
                                           : window.page === "nightlight" ? nightLightPage
                                           : window.page === "power" ? powerPage
                                           : window.page === "notifications" ? notificationsPage
                                           : window.page === "module" ? modulePage
                                           : window.page === "search" ? searchPage
                                           : categoryPage
                        }
                        // Avisos do app e do editor (o último fica até o próximo; o X o fecha).
                        Rectangle {
                            visible: window.notice !== ""
                            Layout.fillWidth: true
                            implicitHeight: noticeRow.implicitHeight + 16
                            radius: ui.geometry.radius_medium
                            color: ui.alpha(window.noticeIsError ? "color.state.negative" : "color.accent.base", 0.12)
                            border.width: ui.geometry.border_width
                            border.color: ui.alpha(window.noticeIsError ? "color.state.negative" : "color.accent.base", 0.5)
                            RowLayout {
                                id: noticeRow
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 4
                                Text {
                                    text: window.notice
                                    color: ui.color("color.text.primary")
                                    font.family: ui.typography.ui_family
                                    font.pointSize: ui.typography.ui_size_pt
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }
                                IconButton {
                                    ui: ui
                                    glyph: "close"
                                    tip: i18n.t("Fechar aviso")
                                    onClicked: window.notice = ""
                                }
                            }
                        }
                        // Alterações do tema ainda não gravadas, nas páginas do Matiz.
                        RowLayout {
                            visible: window.applyKey !== ""
                                     && (window.editor.dirty || window.editor.canUndo || window.editor.canRedo || window.editor.busy)
                            spacing: 8
                            Layout.fillWidth: true

                            Text {
                                text: window.editor.busy ? i18n.t("Trabalhando…")
                                    : window.editor.dirty ? i18n.t("%1 alteração(ões) não salva(s)").arg(window.editor.changes.length)
                                    : i18n.t("Tudo salvo.")
                                color: ui.color("color.text.secondary")
                                font.family: ui.typography.ui_family
                                font.pointSize: ui.typography.ui_size_pt
                                Layout.fillWidth: true
                            }
                            TextButton {
                                ui: ui
                                glyph: "undo"
                                text: i18n.t("Desfazer")
                                enabled: window.editor.canUndo && !window.editor.readOnly
                                onClicked: window.editor.undo()
                            }
                            TextButton {
                                ui: ui
                                glyph: "redo"
                                text: i18n.t("Refazer")
                                enabled: window.editor.canRedo && !window.editor.readOnly
                                onClicked: window.editor.redo()
                            }
                            TextButton {
                                ui: ui
                                text: i18n.t("Salvar")
                                enabled: window.editor.dirty && window.editor.valid && !window.editor.readOnly && !window.editor.busy
                                onClicked: window.requestSave(false)
                            }
                            // Com tudo salvo, aplica o que está gravado (depois de um "Salvar" só, por exemplo).
                            TextButton {
                                ui: ui
                                primary: true
                                glyph: "check"
                                text: window.editor.dirty ? i18n.t("Salvar e aplicar") : i18n.t("Aplicar")
                                enabled: window.editor.valid && !window.editor.readOnly && !window.editor.busy
                                onClicked: {
                                    if (window.editor.dirty) {
                                        window.requestSave(true);
                                    } else {
                                        window.applyAfterSave = true;
                                        window.saveNow();
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    component SectionLabel: Text {
        color: ui.color("color.text.muted")
        font.family: ui.typography.ui_family
        font.pointSize: ui.typography.small_size_pt + 1
        font.weight: ui.typography.title_weight
        Layout.leftMargin: 12
        Layout.topMargin: 2
        Layout.bottomMargin: 4
    }

    Component {
        id: appearancePage
        AppearancePage {
            ui: ui
            editor: window.editor
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: wallpaperPage
        WallpaperPage {
            ui: ui
            editor: window.editor
            settings: window.settings
        }
    }
    Component {
        id: dockPage
        DockPage {
            ui: ui
            editor: window.editor
            settings: window.settings
            revision: window.revision
        }
    }
    Component {
        id: shortcutsPage
        ShortcutsPage {
            ui: ui
        }
    }
    Component {
        id: editorPage
        EditorPage {
            ui: ui
            editor: window.editor
            revision: window.revision
        }
    }
    Component {
        id: applyPage
        ApplyPageFrame {
            ui: ui
            editor: window.editor
        }
    }

    // --- Diálogos ----------------------------------------------------------------------
    ThemedDialog {
        id: saveDialog
        ui: ui
        title: window.applyAfterSave ? i18n.t("Salvar e aplicar?") : i18n.t("Salvar as alterações?")
        text: window.applyAfterSave
            ? (window.applyKey === "layout"
               ? i18n.t("Grava as alterações e mostra o plano do instalador para recriar a barra e o dock (com backup do layout atual).")
               : i18n.t("Grava as alterações e mostra o plano do instalador para atualizar o tema no desktop."))
            : i18n.t("Grava as alterações no seu perfil (%1). Uma cópia da versão anterior fica ao lado.").arg(window.editor.overridesPath)
        acceptText: window.applyAfterSave ? i18n.t("Salvar e aplicar") : i18n.t("Salvar")
        onAccepted: window.saveNow()

        Repeater {
            model: window.editor.changes
            delegate: Text {
                required property var modelData
                text: modelData.path + ": " + modelData.saved + " → " + modelData.edited
                color: ui.color("color.text.secondary")
                font.family: ui.typography.mono_family
                font.pointSize: ui.typography.ui_size_pt - 1
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
    }
    // O plano do instalador (--dry-run): nada muda no desktop sem esta confirmação.
    ThemedDialog {
        id: planDialog
        objectName: "planDialog"
        property string plan: ""
        ui: ui
        acceptText: i18n.t("Aplicar")
        width: Math.min(820, window.width - 80)
        onAccepted: window.editor.confirm()
        onRejected: window.editor.cancelPlan()

        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(planText.implicitHeight + 8, window.height * 0.5)
            contentWidth: availableWidth
            Text {
                id: planText
                text: planDialog.plan
                color: ui.color("color.text.primary")
                font.family: ui.typography.mono_family
                font.pointSize: ui.typography.ui_size_pt - 1
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                width: planDialog.availableWidth - 16
            }
        }
    }
    ThemedDialog {
        id: resetDialog
        ui: ui
        title: i18n.t("Restaurar todos os padrões?")
        text: i18n.t("Todos os tokens do tema voltam aos valores do projeto. Dá para desfazer, e nada é gravado sem Salvar.")
        acceptText: i18n.t("Restaurar")
        onAccepted: {
            window.editor.resetAll();
            window.page = "appearance";
        }
    }

    Component {
        id: aboutPage
        AboutPage {
            ui: ui
            settings: window.settings
        }
    }
    Component {
        id: soundPage
        SoundPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: networkPage
        NetworkPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: bluetoothPage
        BluetoothPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: displayPage
        DisplayPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: nightLightPage
        NightLightPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: powerPage
        PowerPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: notificationsPage
        NotificationsPage {
            ui: ui
            settings: window.settings
            system: systemState.item
            onOpenModule: id => window.openModuleById(id)
        }
    }
    Component {
        id: modulePage
        ModulePage {
            ui: ui
            module: window.openModule
            canGoBack: true
            onBack: window.goBack()
        }
    }
    Component {
        id: categoryPage
        ColumnLayout {
            readonly property var section: window.sectionOf(window.page.slice("category:".length))
            spacing: ui.geometry.spacing_unit * 4
            PageHeader {
                ui: ui
                title: parent.section ? parent.section.name : ""
                Layout.fillWidth: true
            }
            ModuleList {
                ui: ui
                groups: parent.section ? parent.section.groups : []
                Layout.fillWidth: true
                Layout.fillHeight: true
                onChosen: module => window.choose(module)
            }
        }
    }
    Component {
        id: searchPage
        ColumnLayout {
            readonly property var found: window.settings.search(window.searchText)
            spacing: ui.geometry.spacing_unit * 4
            PageHeader {
                ui: ui
                title: i18n.t("Busca")
                description: i18n.t("%1 resultado(s) para “%2”").arg(parent.found.length).arg(window.searchText.trim())
                Layout.fillWidth: true
            }
            ModuleList {
                ui: ui
                groups: parent.found.length > 0 ? [{ id: "", name: "", modules: parent.found }] : []
                emptyText: i18n.t("Nada encontrado.")
                Layout.fillWidth: true
                Layout.fillHeight: true
                onChosen: module => window.choose(module)
            }
        }
    }

    // --- Bordas para redimensionar (a janela não tem a moldura do sistema) -------------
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
}
