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
    required property string initialPage
    required property string initialModule

    // "about", "category:<id>", "search" ou "module".
    property string page: initialPage === "" || initialPage === "about" ? "about" : "category:" + initialPage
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
        window.page = window.returnPage !== "" ? window.returnPage : "about";
        window.openModule = null;
    }

    onWidthChanged: updateBlur()
    onHeightChanged: updateBlur()
    onVisibilityChanged: updateBlur()
    Component.onCompleted: {
        updateBlur();
        if (window.initialModule !== "") {
            const module = window.settings.module(window.initialModule);
            if (module.id !== undefined)
                window.choose(module);
        }
    }
    Connections {
        target: window.settings
        function onThemeChanged() {
            window.updateBlur();
        }
        function onMessage(text, isError) {
            window.notice = text;
        }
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
                                    window.page = "about";
                            }
                            Keys.onEscapePressed: text = ""
                        }

                        ScrollView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentWidth: availableWidth
                            clip: true

                            ColumnLayout {
                                width: parent.width
                                spacing: 2

                                SectionLabel { text: "Matiz" }
                                NavItem {
                                    ui: ui
                                    Layout.fillWidth: true
                                    glyph: "info"
                                    text: i18n.t("Sobre")
                                    selected: window.page === "about"
                                    onClicked: window.page = "about"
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

                    Loader {
                        id: content
                        anchors.fill: parent
                        anchors.margins: 24
                        sourceComponent: window.page === "about" ? aboutPage
                                       : window.page === "module" ? modulePage
                                       : window.page === "search" ? searchPage
                                       : categoryPage
                    }
                    Text {
                        anchors.bottom: parent.bottom
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottomMargin: 6
                        visible: window.notice !== ""
                        text: window.notice
                        color: ui.color("color.state.negative")
                        font.family: ui.typography.ui_family
                        font.pointSize: ui.typography.small_size_pt + 1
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
        id: aboutPage
        AboutPage {
            ui: ui
            settings: window.settings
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
