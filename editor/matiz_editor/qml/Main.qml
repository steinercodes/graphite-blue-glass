pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Janela do editor: seções à esquerda, os tokens da seção no centro e a prévia à direita.
// Toda regra de validação fica no Python (matiz_editor.session); aqui só se apresenta.
Kirigami.ApplicationWindow {
    id: root

    required property var editor
    required property string initialPage
    property string page: initialPage
    property int revision: 0
    property string previewMode: "glass"
    property url wallpaper: ""
    property string notice: ""
    property bool noticeIsError: false

    width: 1440
    height: 860
    minimumWidth: 1100
    minimumHeight: 640
    title: "Matiz — " + root.editor.themeName + (root.editor.dirty ? " •" : "")

    Connections {
        target: root.editor
        function onChanged() {
            root.revision++;
        }
        function onMessage(text, isError) {
            root.notice = text;
            root.noticeIsError = isError;
        }
        function onThemeSwitched() {
            // Um tema derivado pode ter outras cores na paleta: a página relê a lista de tokens.
            pageLoader.active = false;
            pageLoader.active = true;
        }
        function onPlanReady(title, plan, needsPassword) {
            planDialog.title = title;
            planDialog.plan = plan;
            planDialog.needsPassword = needsPassword;
            planDialog.open();
        }
    }

    readonly property var specialPages: [
        { key: "glass", title: i18n.t("Intensidade do Glass") },
        { key: "contrast", title: i18n.t("Contraste") },
        { key: "apply", title: i18n.t("Aplicar no desktop") }
    ]

    pageStack.initialPage: Kirigami.Page {
        id: mainPage
        padding: 0
        title: "Matiz"

        actions: [
            Kirigami.Action {
                text: i18n.t("Desfazer")
                icon.name: "edit-undo"
                shortcut: StandardKey.Undo
                enabled: root.editor.canUndo && !root.editor.readOnly
                onTriggered: root.editor.undo()
            },
            Kirigami.Action {
                text: i18n.t("Refazer")
                icon.name: "edit-redo"
                shortcut: StandardKey.Redo
                enabled: root.editor.canRedo && !root.editor.readOnly
                onTriggered: root.editor.redo()
            },
            Kirigami.Action {
                text: i18n.t("Restaurar padrões")
                icon.name: "edit-reset"
                enabled: !root.editor.readOnly
                onTriggered: resetDialog.open()
            },
            Kirigami.Action {
                text: root.editor.busy ? i18n.t("Trabalhando…") : i18n.t("Gerar")
                icon.name: "run-build"
                tooltip: i18n.t("Gera o tema da edição atual em %1").arg(root.editor.buildDir)
                enabled: root.editor.valid && !root.editor.busy
                onTriggered: root.editor.build()
            },
            Kirigami.Action {
                text: i18n.t("Salvar…")
                icon.name: "document-save"
                shortcut: StandardKey.Save
                enabled: root.editor.dirty && !root.editor.readOnly
                onTriggered: saveDialog.open()
            }
        ]

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: root.editor.readOnly
                type: Kirigami.MessageType.Error
                text: i18n.t("Somente leitura: %1").arg(root.editor.readOnlyReason)
            }
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: !root.editor.valid && !root.editor.readOnly
                type: Kirigami.MessageType.Warning
                text: i18n.t("A edição atual não pode ser salva: %1 problema(s). %2")
                    .arg(root.editor.issues.length).arg(root.editor.issues.slice(0, 3).join(" · "))
            }
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: root.notice.length > 0
                type: root.noticeIsError ? Kirigami.MessageType.Error : Kirigami.MessageType.Positive
                text: root.notice
                showCloseButton: true
                onVisibleChanged: if (!visible) root.notice = ""
            }

            RowLayout {
                spacing: 0
                Layout.fillWidth: true
                Layout.fillHeight: true

                // Tema e seções.
                ColumnLayout {
                    spacing: 0
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 13
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 13
                    Layout.fillHeight: true

                    QQC2.ComboBox {
                        id: themeBox
                        Layout.fillWidth: true
                        Layout.margins: Kirigami.Units.smallSpacing
                        model: root.editor.themes
                        textRole: "name"
                        valueRole: "slug"
                        enabled: root.editor.canSwitchTheme
                        // Busca na lista, não indexOfValue: este roda antes de o modelo carregar e devolve -1.
                        currentIndex: root.editor.themes.findIndex(entry => entry.slug === root.editor.theme)
                        QQC2.ToolTip.text: root.editor.canSwitchTheme ? i18n.t("Tema em edição")
                            : i18n.t("Tema em edição (a sobreposição indicada vale só para ele)")
                        QQC2.ToolTip.visible: hovered
                        onActivated: {
                            if (!root.editor.selectTheme(currentValue))
                                currentIndex = root.editor.themes.findIndex(entry => entry.slug === root.editor.theme);
                        }
                    }

                    QQC2.ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        ListView {
                            id: sectionList
                            model: root.editor.sections.concat(root.specialPages)
                            currentIndex: -1
                            delegate: QQC2.ItemDelegate {
                                id: entry
                                required property var modelData
                                width: ListView.view.width
                                highlighted: root.page === modelData.key
                                text: modelData.title
                                onClicked: root.page = modelData.key

                                contentItem: RowLayout {
                                    QQC2.Label {
                                        text: entry.text
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }
                                    QQC2.Label {
                                        // As páginas Glass e Contraste não têm contagem de alterados.
                                        readonly property int count: entry.modelData.changed || 0
                                        visible: count > 0
                                        text: String(count)
                                        color: Kirigami.Theme.highlightColor
                                        font.weight: Font.DemiBold
                                    }
                                }
                            }
                        }
                    }
                }
                Kirigami.Separator {
                    Layout.fillHeight: true
                }

                // Página da seção.
                QQC2.ScrollView {
                    id: editorScroll
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: availableWidth

                    Loader {
                        id: pageLoader
                        width: editorScroll.availableWidth
                        sourceComponent: root.page === "glass" ? glassPage
                            : root.page === "contrast" ? contrastPage
                            : root.page === "apply" ? applyPage : tokensPage
                    }
                }
                Kirigami.Separator {
                    Layout.fillHeight: true
                }

                // Prévia.
                ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 26
                    Layout.fillHeight: true
                    Layout.margins: Kirigami.Units.largeSpacing

                    RowLayout {
                        Layout.fillWidth: true

                        Kirigami.Heading {
                            level: 4
                            text: i18n.t("Prévia")
                            Layout.fillWidth: true
                        }
                        QQC2.ButtonGroup {
                            id: modeGroup
                        }
                        QQC2.Button {
                            text: "Glass"
                            checkable: true
                            checked: root.previewMode === "glass"
                            QQC2.ButtonGroup.group: modeGroup
                            onClicked: root.previewMode = "glass"
                        }
                        QQC2.Button {
                            text: "Solid"
                            checkable: true
                            checked: root.previewMode === "solid"
                            QQC2.ButtonGroup.group: modeGroup
                            onClicked: root.previewMode = "solid"
                        }
                        QQC2.ToolButton {
                            icon.name: "insert-image"
                            text: i18n.t("Fundo")
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: i18n.t("Escolher a imagem de fundo da prévia")
                            QQC2.ToolTip.visible: hovered
                            onClicked: wallpaperDialog.open()
                        }
                    }
                    Preview {
                        theme: root.editor.preview
                        mode: root.previewMode
                        wallpaper: root.wallpaper
                        visible: root.editor.valid || root.editor.preview.colors !== undefined
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                    }
                    QQC2.Label {
                        text: root.previewMode === "glass"
                            ? i18n.t("Barra, cartões, dock e dicas com a opacidade do Glass e blur. Janelas de aplicativos ficam opacas (Breeze).")
                            : i18n.t("Solid: todas as superfícies opacas.")
                        wrapMode: Text.Wrap
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        Layout.fillWidth: true
                    }
                }
            }

            QQC2.Label {
                text: i18n.t("Sobreposição: %1").arg(root.editor.overridesPath)
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                elide: Text.ElideMiddle
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
            }
        }
    }

    Component {
        id: tokensPage

        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Heading {
                level: 2
                text: (root.editor.sections.find(s => s.key === root.page) || { title: "" }).title
                Layout.margins: Kirigami.Units.largeSpacing
            }
            Repeater {
                model: root.editor.paths(root.page)
                delegate: FieldRow {
                    required property string modelData
                    editor: root.editor
                    path: modelData
                    revision: root.revision
                    readOnly: root.editor.readOnly
                    Layout.leftMargin: Kirigami.Units.largeSpacing
                    Layout.rightMargin: Kirigami.Units.largeSpacing
                }
            }
            Item {
                Layout.preferredHeight: Kirigami.Units.largeSpacing
            }
        }
    }

    Component {
        id: applyPage

        ApplyPage {
            editor: root.editor
        }
    }

    Component {
        id: glassPage

        ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Heading {
                level: 2
                text: i18n.t("Intensidade do Glass")
                Layout.margins: Kirigami.Units.largeSpacing
            }
            QQC2.Label {
                text: i18n.t("Um único controle regula a translucidez da barra, dos menus, das dicas, dos widgets e do terminal. O limite é o maior nível em que todas as regras de contraste continuam valendo.")
                wrapMode: Text.Wrap
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
                Layout.rightMargin: Kirigami.Units.largeSpacing
            }
            RowLayout {
                enabled: root.editor.glassRange.length === 2 && !root.editor.readOnly
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.largeSpacing

                QQC2.Label {
                    text: i18n.t("Discreto")
                }
                QQC2.Slider {
                    from: root.editor.glassRange.length === 2 ? root.editor.glassRange[0] : 0
                    to: root.editor.glassRange.length === 2 ? root.editor.glassRange[1] : 1
                    stepSize: 0.01
                    value: root.editor.glassLevel
                    Layout.fillWidth: true
                    onMoved: root.editor.setValue("modes.glass.level", value, true)
                }
                QQC2.Label {
                    text: i18n.t("Intenso")
                }
                QQC2.Label {
                    text: Number(root.editor.glassLevel).toFixed(2)
                    font.family: "monospace"
                    font.weight: Font.DemiBold
                }
            }
            QQC2.Label {
                text: root.editor.glassRange.length === 2
                    ? i18n.t("Máximo legível com as cores atuais: %1").arg(Number(root.editor.glassRange[1]).toFixed(2))
                    : i18n.t("Corrija os problemas da edição para ajustar o Glass.")
                color: Kirigami.Theme.disabledTextColor
                Layout.leftMargin: Kirigami.Units.largeSpacing
            }
            Kirigami.FormLayout {
                Layout.fillWidth: true

                // Só o que o nível controla: as janelas de aplicativos ficam opacas (ADR 0006).
                Repeater {
                    model: root.editor.preview.opacity ? [
                        ["panel", i18n.t("Barra, dock e widgets")],
                        ["popup", i18n.t("Menus e popups")],
                        ["tooltip", i18n.t("Dicas")],
                        ["terminal", i18n.t("Terminal")]
                    ] : []
                    delegate: QQC2.Label {
                        required property var modelData
                        Kirigami.FormData.label: modelData[1] + ":"
                        text: i18n.t("%1% de opacidade").arg(Math.round(root.editor.preview.opacity.glass[modelData[0]] * 100))
                    }
                }
            }
        }
    }

    Component {
        id: contrastPage

        ColumnLayout {
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Heading {
                level: 2
                text: i18n.t("Contraste")
                Layout.margins: Kirigami.Units.largeSpacing
            }
            QQC2.Label {
                text: i18n.t("Em superfícies translúcidas vale o pior fundo: a superfície sobre preto ou sobre branco.")
                wrapMode: Text.Wrap
                color: Kirigami.Theme.disabledTextColor
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
            }
            Repeater {
                model: root.editor.checks
                delegate: RowLayout {
                    id: check
                    required property var modelData
                    spacing: Kirigami.Units.largeSpacing
                    Layout.fillWidth: true
                    Layout.leftMargin: Kirigami.Units.largeSpacing
                    Layout.rightMargin: Kirigami.Units.largeSpacing

                    Rectangle {
                        implicitWidth: Kirigami.Units.gridUnit * 2.5
                        implicitHeight: Kirigami.Units.gridUnit * 1.5
                        radius: Kirigami.Units.cornerRadius
                        color: check.modelData.background
                        border.color: Kirigami.Theme.disabledTextColor

                        QQC2.Label {
                            anchors.centerIn: parent
                            text: "Aa"
                            color: check.modelData.foreground
                            font.weight: Font.DemiBold
                        }
                    }
                    QQC2.Label {
                        text: check.modelData.label
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    QQC2.Label {
                        text: check.modelData.mode === "glass" ? "Glass" : "Solid"
                        color: Kirigami.Theme.disabledTextColor
                    }
                    QQC2.Label {
                        text: i18n.t("%1:1 (mín. %2)").arg(Number(check.modelData.ratio).toFixed(2)).arg(check.modelData.minimum)
                        font.family: "monospace"
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 9
                    }
                    QQC2.Label {
                        text: check.modelData.passed ? check.modelData.gradeLabel : i18n.t("falha")
                        color: !check.modelData.passed ? Kirigami.Theme.negativeTextColor
                            : check.modelData.grade === "AA" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                        font.weight: Font.DemiBold
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                    }
                }
            }
        }
    }

    Kirigami.PromptDialog {
        id: saveDialog
        title: i18n.t("Salvar a sobreposição?")
        standardButtons: Kirigami.Dialog.Save | Kirigami.Dialog.Cancel
        onAccepted: root.editor.save()

        ColumnLayout {
            QQC2.Label {
                text: i18n.t("Tokens que mudam em relação ao arquivo gravado:")
            }
            Repeater {
                model: root.editor.changes
                delegate: QQC2.Label {
                    required property var modelData
                    text: modelData.path + ": " + modelData.saved + " → " + modelData.edited
                    font.family: "monospace"
                    elide: Text.ElideRight
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 40
                }
            }
        }
    }

    // O plano do instalador (--dry-run) de uma ação da página Aplicar: nada muda sem esta confirmação.
    Kirigami.PromptDialog {
        id: planDialog

        property string plan
        property bool needsPassword

        objectName: "planDialog"
        subtitle: needsPassword
            ? i18n.t("Depois de Aplicar, o sistema pede a senha de administrador; nada muda se ela for cancelada.")
            : i18n.t("O instalador faz backup do que troca.")
        standardButtons: Kirigami.Dialog.Apply | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 44
        onApplied: {
            close();
            root.editor.confirm();
        }
        onRejected: root.editor.cancelPlan()

        QQC2.ScrollView {
            implicitHeight: Math.min(planText.implicitHeight, Kirigami.Units.gridUnit * 22)

            QQC2.Label {
                id: planText
                text: planDialog.plan
                font.family: "monospace"
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
        }
    }

    Kirigami.PromptDialog {
        id: resetDialog
        title: i18n.t("Restaurar todos os padrões?")
        subtitle: i18n.t("Todos os tokens voltam aos valores do projeto. Dá para desfazer.")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        onAccepted: root.editor.resetAll()
    }

    FileDialog {
        id: wallpaperDialog
        title: i18n.t("Imagem de fundo da prévia")
        nameFilters: [i18n.t("Imagens (*.png *.jpg *.jpeg *.webp)")]
        onAccepted: root.wallpaper = selectedFile
    }
}
