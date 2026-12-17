pragma ComponentBehavior: Bound

// Editor do tema (ADR 0004) dentro das Configurações: as seções dos tokens, a página de contraste
// e a prévia Glass/Solid. Os controles de cada token são os do editor (FieldRow); as regras ficam
// no Python (matiz_editor.session).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../matiz_editor/qml" as EditorUi

ColumnLayout {
    id: root
    required property Ui ui
    required property var editor
    required property int revision
    property string section: "palette"
    property string previewMode: "glass"

    spacing: ui.geometry.spacing_unit * 4

    PageHeader {
        ui: root.ui
        title: i18n.t("Editor do tema")
        description: i18n.t("Cada cor, medida e fonte do tema %1. Nada é gravado sem Salvar, e nenhuma edição que deixe texto ilegível pode ser salva.").arg(root.editor.themeName)
        Layout.fillWidth: true
    }

    // Seções.
    Flow {
        spacing: root.ui.geometry.spacing_unit * 2
        Layout.fillWidth: true
        Repeater {
            model: root.editor.sections.concat([{ key: "contrast", title: i18n.t("Contraste"), changed: 0 }])
            delegate: TextButton {
                required property var modelData
                ui: root.ui
                primary: root.section === modelData.key
                text: modelData.changed > 0 ? i18n.t("%1 (%2)").arg(modelData.title).arg(modelData.changed) : modelData.title
                onClicked: root.section = modelData.key
            }
        }
    }

    RowLayout {
        spacing: root.ui.geometry.spacing_unit * 4
        Layout.fillWidth: true
        Layout.fillHeight: true

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 420
            Layout.preferredWidth: 600
            radius: root.ui.geometry.radius_large
            color: root.ui.surface("color.surface.view", "view")
            border.width: root.ui.geometry.border_width
            border.color: root.ui.color("color.border.subtle")
            clip: true

            ScrollView {
                id: scroll
                anchors.fill: parent
                anchors.margins: root.ui.geometry.card_padding
                contentWidth: availableWidth

                Loader {
                    width: scroll.availableWidth
                    sourceComponent: root.section === "contrast" ? contrastList : tokenList
                }
            }
        }

        // Prévia.
        ColumnLayout {
            spacing: root.ui.geometry.spacing_unit * 2
            readonly property real side: Math.max(320, Math.min(520, root.width * 0.42))
            Layout.preferredWidth: side
            Layout.maximumWidth: side
            Layout.fillHeight: true
            clip: true

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: i18n.t("Prévia")
                    color: root.ui.color("color.text.secondary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                    font.weight: root.ui.typography.title_weight
                    Layout.fillWidth: true
                }
                TextButton {
                    ui: root.ui
                    text: "Glass"
                    primary: root.previewMode === "glass"
                    onClicked: root.previewMode = "glass"
                }
                TextButton {
                    ui: root.ui
                    text: "Solid"
                    primary: root.previewMode === "solid"
                    onClicked: root.previewMode = "solid"
                }
            }
            EditorUi.Preview {
                clip: true
                Layout.maximumWidth: parent.side
                theme: root.editor.preview
                mode: root.previewMode
                visible: root.editor.preview.colors !== undefined
                Layout.fillWidth: true
                Layout.fillHeight: true
            }
        }
    }

    Component {
        id: tokenList
        ColumnLayout {
            spacing: root.ui.geometry.spacing_unit * 2
            Repeater {
                model: root.editor.paths(root.section)
                delegate: EditorUi.FieldRow {
                    required property string modelData
                    editor: root.editor
                    path: modelData
                    revision: root.revision
                    readOnly: root.editor.readOnly
                }
            }
        }
    }

    Component {
        id: contrastList
        ColumnLayout {
            spacing: root.ui.geometry.spacing_unit * 2
            Text {
                text: i18n.t("Em superfícies translúcidas vale o pior fundo: a superfície sobre preto ou sobre branco.")
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            Repeater {
                model: root.editor.checks
                delegate: RowLayout {
                    id: check
                    required property var modelData
                    spacing: root.ui.geometry.spacing_unit * 3
                    Layout.fillWidth: true
                    Rectangle {
                        implicitWidth: 44
                        implicitHeight: 26
                        radius: root.ui.geometry.radius_small
                        color: check.modelData.background
                        border.width: 1
                        border.color: root.ui.color("color.border.subtle")
                        Text {
                            anchors.centerIn: parent
                            text: "Aa"
                            color: check.modelData.foreground
                            font.weight: Font.DemiBold
                        }
                    }
                    Text {
                        text: check.modelData.label
                        color: root.ui.color("color.text.primary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Text {
                        text: check.modelData.mode === "glass" ? "Glass" : "Solid"
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                    }
                    Text {
                        text: i18n.t("%1:1 (mín. %2)").arg(Number(check.modelData.ratio).toFixed(2)).arg(check.modelData.minimum)
                        color: root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.mono_family
                        font.pointSize: root.ui.typography.ui_size_pt - 1
                        Layout.preferredWidth: 130
                    }
                    Text {
                        text: check.modelData.passed ? check.modelData.gradeLabel : i18n.t("falha")
                        color: !check.modelData.passed ? root.ui.color("color.state.negative")
                             : check.modelData.grade === "AA" ? root.ui.color("color.state.positive") : root.ui.color("color.state.neutral")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                        font.weight: Font.DemiBold
                        Layout.preferredWidth: 90
                    }
                }
            }
        }
    }
}
