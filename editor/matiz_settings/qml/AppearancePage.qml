// Aparência (ADR 0020, etapa 2): tema, modo Solid/Glass, intensidade do Glass e cor de destaque.
// As escolhas mudam a edição do tema (o editor, matiz_editor.bridge); "Salvar e aplicar", no
// rodapé, grava e manda ao instalador. O modo é do desktop: trocá-lo é uma ação do instalador, com
// o plano antes, como na página Aplicar.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root
    required property Ui ui
    required property var editor
    signal openModule(string id)

    readonly property var range: editor.glassRange
    readonly property var preview: editor.preview
    readonly property string desktopMode: editor.installedMode
    readonly property bool sameTheme: editor.installedTheme === editor.theme

    contentWidth: availableWidth
    // A página ocupa o que o layout der (sem isso, a largura dela seguiria a do conteúdo, que segue
    // a dela, e o Qt avisa do ciclo ao voltar de um módulo do KDE).
    implicitWidth: 0
    implicitHeight: 0
    clip: true
    Component.onCompleted: editor.refreshStatus()

    ColumnLayout {
        width: root.availableWidth
        spacing: root.ui.geometry.spacing_unit * 5

        PageHeader {
            ui: root.ui
            title: i18n.t("Aparência")
            description: i18n.t("Personalize o visual do sistema e a transparência das janelas.")
            Layout.fillWidth: true
        }

        // --- Tema ----------------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Tema")
            description: root.editor.installedTheme === "" ? i18n.t("Nenhum tema do Matiz instalado ainda.")
                       : root.sameTheme ? i18n.t("Editando o tema instalado.")
                       : i18n.t("Editando outro tema: aplicar troca o tema instalado.")
            Layout.fillWidth: true

            Flow {
                spacing: root.ui.geometry.spacing_unit * 2
                Layout.fillWidth: true
                Repeater {
                    model: root.editor.themes
                    delegate: TextButton {
                        required property var modelData
                        ui: root.ui
                        primary: modelData.slug === root.editor.theme
                        enabled: root.editor.canSwitchTheme || primary
                        glyph: modelData.slug === root.editor.installedTheme ? "check" : ""
                        text: modelData.name
                        onClicked: root.editor.selectTheme(modelData.slug)
                    }
                }
            }
        }

        // --- Modo ----------------------------------------------------------------------
        ColumnLayout {
            spacing: root.ui.geometry.spacing_unit * 2
            Layout.fillWidth: true
            Text {
                text: i18n.t("Modo visual")
                color: root.ui.color("color.text.secondary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt + 1
                font.weight: root.ui.typography.title_weight
                font.capitalization: Font.AllUppercase
                font.letterSpacing: 0.6
            }
            GridLayout {
                columns: root.availableWidth > 720 ? 2 : 1
                columnSpacing: root.ui.geometry.spacing_unit * 4
                rowSpacing: root.ui.geometry.spacing_unit * 4
                Layout.fillWidth: true
                Repeater {
                    model: [
                        { mode: "solid", title: i18n.t("Solid"), text: i18n.t("Superfícies opacas, sem desfoque: o mais leve e o de leitura mais firme.") },
                        { mode: "glass", title: i18n.t("Glass"), text: i18n.t("Barra, dock, menus e dicas translúcidos, com o desfoque do KWin por trás.") }
                    ]
                    delegate: ModeCard {
                        required property var modelData
                        ui: root.ui
                        mode: modelData.mode
                        preview: root.preview
                        title: modelData.title
                        description: modelData.text
                        selected: root.sameTheme && root.desktopMode === modelData.mode
                        enabled: !root.editor.busy
                        Layout.fillWidth: true
                        onClicked: {
                            if (!selected)
                                root.editor.prepare("theme", "apply", modelData.mode);
                        }
                    }
                }
            }
        }

        // --- Transparência ---------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Transparência do Glass")
            description: i18n.t("Um controle só para a barra, o dock, os menus, as dicas e o terminal. O máximo é o nível em que todo texto continua legível.")
            Layout.fillWidth: true

            RowLayout {
                spacing: root.ui.geometry.spacing_unit * 3
                Layout.fillWidth: true
                Text {
                    text: i18n.t("Discreto")
                    color: root.ui.color("color.text.muted")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                }
                ThemedSlider {
                    ui: root.ui
                    enabled: root.range.length === 2 && !root.editor.readOnly
                    from: root.range.length === 2 ? root.range[0] : 0
                    to: root.range.length === 2 ? root.range[1] : 1
                    stepSize: 0.01
                    value: root.editor.glassLevel
                    Accessible.name: i18n.t("Transparência do Glass")
                    Layout.fillWidth: true
                    onMoved: root.editor.setValue("modes.glass.level", value, true)
                }
                Text {
                    text: i18n.t("Intenso")
                    color: root.ui.color("color.text.muted")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                }
            }
            Text {
                text: root.preview.opacity
                    ? i18n.t("Barra e dock com %1% de opacidade; menus com %2%.")
                        .arg(Math.round(root.preview.opacity.glass.panel * 100)).arg(Math.round(root.preview.opacity.glass.popup * 100))
                    : i18n.t("Corrija os problemas da edição para ajustar o Glass.")
                color: root.ui.color("color.text.secondary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
            }
            ModuleRow {
                ui: root.ui
                module: ({ name: i18n.t("Intensidade do desfoque"), description: i18n.t("O desfoque atrás das superfícies é do KWin: ajuste-o no efeito Desfocar."), kind: "qml" })
                Layout.fillWidth: true
                onClicked: root.openModule("kcm_kwin_effects")
            }
        }

        // --- Cor de destaque ---------------------------------------------------------------
        Card {
            ui: root.ui
            title: i18n.t("Cor de destaque")
            description: root.editor.accent === ""
                ? i18n.t("A cor de destaque foi editada à mão; troque-a no editor do tema.")
                : i18n.t("Foco, seleção, itens ativos e barras de progresso. Só aparecem as cores que mantêm o texto legível.")
            Layout.fillWidth: true

            Flow {
                visible: root.editor.accent !== ""
                spacing: root.ui.geometry.spacing_unit * 2
                Layout.fillWidth: true
                Repeater {
                    model: root.editor.accentChoices
                    delegate: Swatch {
                        required property var modelData
                        ui: root.ui
                        swatch: modelData.hex
                        text: modelData.name
                        selected: root.editor.accent === modelData.name
                        enabled: !root.editor.readOnly
                        onClicked: root.editor.setAccent(modelData.name)
                    }
                }
            }
        }
        Item { Layout.preferredHeight: root.ui.geometry.spacing_unit * 2 }
    }
}
