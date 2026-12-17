pragma ComponentBehavior: Bound

// Dock e widgets (ADR 0020, etapa 3): os tokens do layout (`[layout]`, ADR 0008) com controles no
// tema. As mudanças são edições do tema, como na Aparência; "Salvar e aplicar" desta página roda o
// `layout apply` do instalador, que recria a barra e o dock com backup do layout atual.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ScrollView {
    id: root
    required property Ui ui
    required property var editor
    required property var settings
    required property int revision

    // O valor e os limites de um token, relidos a cada edição.
    function field(path) {
        return root.revision >= 0 ? root.editor.field(path) : ({});
    }
    readonly property var position: field("layout.dock.position")
    readonly property var iconSize: field("layout.dock.icon_size")
    readonly property var visibility: field("layout.dock.visibility")
    readonly property var dockApps: field("layout.dock.apps")
    readonly property var barHeight: field("layout.topbar.height")
    readonly property var label: field("layout.topbar.launcher_label")
    readonly property var widgets: field("layout.desktop.widgets")
    readonly property var described: root.settings.describeApps(root.dockApps.value || "")

    function setApps(uris) {
        root.editor.setValue("layout.dock.apps", uris.join("\n"), false);
    }
    function moveApp(index, step) {
        const uris = root.described.map(app => app.uri);
        const target = index + step;
        if (target < 0 || target >= uris.length)
            return;
        const item = uris.splice(index, 1)[0];
        uris.splice(target, 0, item);
        root.setApps(uris);
    }
    function removeApp(index) {
        const uris = root.described.map(app => app.uri);
        uris.splice(index, 1);
        root.setApps(uris);
    }
    function addApp(uri) {
        const uris = root.described.map(app => app.uri);
        if (uris.indexOf(uri) < 0)
            root.setApps(uris.concat([uri]));
    }

    contentWidth: availableWidth
    // A página ocupa o que o layout der (sem isso, a largura dela seguiria a do conteúdo, que segue
    // a dela, e o Qt avisa do ciclo ao voltar de um módulo do KDE).
    implicitWidth: 0
    implicitHeight: 0
    clip: true

    ColumnLayout {
        width: root.availableWidth - 12
        spacing: root.ui.geometry.spacing_unit * 5

        PageHeader {
            ui: root.ui
            title: i18n.t("Dock e widgets")
            description: i18n.t("A barra superior, o dock e os widgets da área de trabalho. Aplicar recria a barra e o dock com estes valores; o layout atual vai antes para um backup.")
            Layout.fillWidth: true
        }

        // --- Dock -------------------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Dock")
            Layout.fillWidth: true

            GridLayout {
                columns: 2
                columnSpacing: root.ui.geometry.spacing_unit * 6
                rowSpacing: root.ui.geometry.spacing_unit * 4
                Layout.fillWidth: true

                FieldLabel {
                    ui: root.ui
                    text: i18n.t("Posição")
                    Layout.preferredWidth: 220
                }
                Segmented {
                    ui: root.ui
                    value: root.position.value || ""
                    options: [
                        { value: "bottom", text: i18n.t("Embaixo") },
                        { value: "left", text: i18n.t("À esquerda") },
                        { value: "right", text: i18n.t("À direita") }
                    ]
                    Layout.fillWidth: true
                    onChosen: value => root.editor.setValue("layout.dock.position", value, false)
                }

                FieldLabel {
                    ui: root.ui
                    text: i18n.t("Tamanho dos ícones")
                    hint: i18n.t("%1 px").arg(root.iconSize.value)
                    Layout.preferredWidth: 220
                }
                ThemedSlider {
                    ui: root.ui
                    from: root.iconSize.minimum || 0
                    to: root.iconSize.maximum || 1
                    stepSize: 4
                    snapMode: Slider.SnapAlways
                    value: root.iconSize.value || 0
                    Accessible.name: i18n.t("Tamanho dos ícones")
                    Layout.fillWidth: true
                    onMoved: root.editor.setValue("layout.dock.icon_size", value, true)
                }

                FieldLabel {
                    ui: root.ui
                    text: i18n.t("Visibilidade")
                    Layout.preferredWidth: 220
                }
                Segmented {
                    ui: root.ui
                    value: root.visibility.value || ""
                    options: [
                        { value: "always", text: i18n.t("Sempre visível") },
                        { value: "dodge", text: i18n.t("Esconde sob as janelas") },
                        { value: "autohide", text: i18n.t("Esconde sozinho") }
                    ]
                    Layout.fillWidth: true
                    onChosen: value => root.editor.setValue("layout.dock.visibility", value, false)
                }
            }
        }

        // --- Apps fixos -----------------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Apps fixos no dock")
            description: i18n.t("Na ordem do dock. Um app que não está instalado fica de fora do dock até ser instalado.")
            Layout.fillWidth: true

            Repeater {
                model: root.described
                delegate: RowLayout {
                    id: appRow
                    required property var modelData
                    required property int index
                    spacing: root.ui.geometry.spacing_unit * 3
                    Layout.fillWidth: true

                    Kirigami.Icon {
                        source: appRow.modelData.icon || "application-x-executable"
                        Layout.preferredWidth: 28
                        Layout.preferredHeight: 28
                        opacity: appRow.modelData.missing ? 0.4 : 1
                    }
                    ColumnLayout {
                        spacing: 0
                        Layout.fillWidth: true
                        Text {
                            text: appRow.modelData.name
                            color: root.ui.color("color.text.primary")
                            font.family: root.ui.typography.ui_family
                            font.pointSize: root.ui.typography.ui_size_pt
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Text {
                            visible: appRow.modelData.missing
                            text: i18n.t("Não instalado")
                            color: root.ui.color("color.state.neutral")
                            font.family: root.ui.typography.ui_family
                            font.pointSize: root.ui.typography.small_size_pt + 1
                        }
                    }
                    IconButton {
                        ui: root.ui
                        glyph: "up"
                        tip: i18n.t("Mover para cima")
                        enabled: appRow.index > 0
                        onClicked: root.moveApp(appRow.index, -1)
                    }
                    IconButton {
                        ui: root.ui
                        glyph: "up"
                        rotation: 180
                        tip: i18n.t("Mover para baixo")
                        enabled: appRow.index < root.described.length - 1
                        onClicked: root.moveApp(appRow.index, 1)
                    }
                    IconButton {
                        ui: root.ui
                        glyph: "close"
                        tip: i18n.t("Tirar do dock")
                        onClicked: root.removeApp(appRow.index)
                    }
                }
            }
            TextButton {
                ui: root.ui
                glyph: "plus"
                text: i18n.t("Adicionar app…")
                onClicked: picker.open()
            }
        }

        // --- Barra superior ----------------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Barra superior")
            Layout.fillWidth: true

            GridLayout {
                columns: 2
                columnSpacing: root.ui.geometry.spacing_unit * 6
                rowSpacing: root.ui.geometry.spacing_unit * 4
                Layout.fillWidth: true

                FieldLabel {
                    ui: root.ui
                    text: i18n.t("Altura")
                    hint: i18n.t("%1 px").arg(root.barHeight.value)
                    Layout.preferredWidth: 220
                }
                ThemedSlider {
                    ui: root.ui
                    from: root.barHeight.minimum || 0
                    to: root.barHeight.maximum || 1
                    stepSize: 2
                    snapMode: Slider.SnapAlways
                    value: root.barHeight.value || 0
                    Accessible.name: i18n.t("Altura")
                    Layout.fillWidth: true
                    onMoved: root.editor.setValue("layout.topbar.height", value, true)
                }

                FieldLabel {
                    ui: root.ui
                    text: i18n.t("Texto do lançador")
                    hint: i18n.t("O botão da tecla Meta, à esquerda da barra.")
                    Layout.preferredWidth: 220
                }
                TextField {
                    id: labelField
                    text: root.label.value || ""
                    color: root.ui.color("color.text.primary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                    Layout.fillWidth: true
                    background: Rectangle {
                        implicitHeight: root.ui.geometry.control_height + 6
                        radius: root.ui.geometry.radius_medium
                        color: root.ui.color("color.surface.input")
                        border.width: labelField.activeFocus ? 2 : root.ui.geometry.border_width
                        border.color: labelField.activeFocus ? root.ui.color("color.state.focus") : root.ui.color("color.border.subtle")
                    }
                    onEditingFinished: root.editor.setValue("layout.topbar.launcher_label", text, false)
                }
            }
        }

        // --- Área de trabalho ---------------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Área de trabalho")
            Layout.fillWidth: true

            ThemedSwitch {
                ui: root.ui
                text: i18n.t("Widgets na área de trabalho: relógio, player, monitores do sistema e da rede, e clima")
                checked: root.widgets.value === true
                Layout.fillWidth: true
                onToggled: root.editor.setValue("layout.desktop.widgets", checked, false)
            }
        }
        Item { Layout.preferredHeight: root.ui.geometry.spacing_unit * 2 }
    }

    // Escolha de um app instalado para o dock.
    ThemedDialog {
        id: picker
        ui: root.ui
        title: i18n.t("Adicionar ao dock")
        acceptText: i18n.t("Fechar")
        showCancel: false
        property var all: []
        readonly property var shown: {
            const words = search.text.toLowerCase().split(" ").filter(w => w !== "");
            return picker.all.filter(app => words.every(w => app.name.toLowerCase().indexOf(w) >= 0));
        }
        onOpened: {
            if (picker.all.length === 0)
                picker.all = root.settings.installedApps();
            search.text = "";
            search.forceActiveFocus();
        }

        TextField {
            id: search
            placeholderText: i18n.t("Buscar apps")
            color: root.ui.color("color.text.primary")
            placeholderTextColor: root.ui.color("color.text.muted")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
            Layout.fillWidth: true
            background: Rectangle {
                implicitHeight: root.ui.geometry.control_height + 6
                radius: root.ui.geometry.radius_medium
                color: root.ui.color("color.surface.input")
                border.width: search.activeFocus ? 2 : root.ui.geometry.border_width
                border.color: search.activeFocus ? root.ui.color("color.state.focus") : root.ui.color("color.border.subtle")
            }
        }
        ListView {
            id: list
            model: picker.shown
            clip: true
            Layout.fillWidth: true
            Layout.preferredHeight: 320
            ScrollBar.vertical: ScrollBar {}
            delegate: AbstractButton {
                id: choice
                required property var modelData
                width: ListView.view.width
                implicitHeight: 40
                hoverEnabled: true
                readonly property bool added: root.described.some(app => app.uri === choice.modelData.uri)
                enabled: !added
                background: Rectangle {
                    radius: root.ui.geometry.radius_medium
                    color: choice.hovered ? root.ui.alpha("color.surface.active", 0.6) : "transparent"
                }
                contentItem: RowLayout {
                    spacing: root.ui.geometry.spacing_unit * 3
                    Kirigami.Icon {
                        source: choice.modelData.icon || "application-x-executable"
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 24
                        Layout.leftMargin: 8
                    }
                    Text {
                        text: choice.modelData.name
                        color: choice.added ? root.ui.color("color.text.muted") : root.ui.color("color.text.primary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Text {
                        visible: choice.added
                        text: i18n.t("No dock")
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt + 1
                        Layout.rightMargin: 8
                    }
                }
                onClicked: root.addApp(choice.modelData.uri)
            }
        }
    }
}
