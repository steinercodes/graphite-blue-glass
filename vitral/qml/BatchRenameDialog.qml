// Renomear vários itens (F2 com mais de um selecionado): numerar com um modelo, localizar e
// substituir, ou mudar maiúsculas. A lista mostra os nomes novos antes de confirmar, e o
// botão fica desligado se dois itens fossem ficar com o mesmo nome. Ctrl+Z desfaz tudo.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ThemedDialog {
    id: dialog
    required property var operations
    property var urls: []
    property string mode: "number"
    readonly property var preview: opened ? operations.batchPreview(urls, mode === "case" ? caseMode : mode, first.text, second.text, startBox.value) : ({ names: [], error: "" })
    property string caseMode: "title"

    title: i18n.t("Renomear %1 itens").arg(urls.length)
    acceptText: i18n.t("Renomear")
    acceptEnabled: preview.error === "" && urls.length > 0
    onOpened: {
        first.text = mode === "number" ? i18n.t("Arquivo ###") : "";
        second.text = "";
        first.forceActiveFocus();
        first.selectAll();
    }
    onAccepted: operations.batchRename(urls, mode === "case" ? caseMode : mode, first.text, second.text, startBox.value)

    component Field: TextField {
        color: dialog.ui.color("color.text.primary")
        selectionColor: dialog.ui.color("color.selection.background")
        selectedTextColor: dialog.ui.color("color.text.on_selection")
        placeholderTextColor: dialog.ui.color("color.text.muted")
        font.family: dialog.ui.typography.ui_family
        font.pointSize: dialog.ui.typography.ui_size_pt
        background: Rectangle {
            radius: dialog.ui.geometry.radius_small
            color: dialog.ui.color("color.surface.input")
            border.width: dialog.ui.geometry.border_width
            border.color: parent.activeFocus ? dialog.ui.color("color.state.focus") : dialog.ui.color("color.border.strong")
        }
        onAccepted: if (dialog.acceptEnabled) dialog.accept()
    }
    component FieldCaption: Text {
        color: dialog.ui.color("color.text.secondary")
        font.family: dialog.ui.typography.ui_family
        font.pointSize: dialog.ui.typography.small_size_pt + 1
    }

    ColumnLayout {
        width: 460
        spacing: 12

        // Modo
        Row {
            spacing: 6
            Repeater {
                model: [["number", i18n.t("Numerar")], ["replace", i18n.t("Substituir")], ["case", i18n.t("Maiúsculas")]]
                delegate: ActionButton {
                    required property var modelData
                    ui: dialog.ui
                    text: modelData[1]
                    role: dialog.mode === modelData[0] ? "accent" : "neutral"
                    onClicked: {
                        dialog.mode = modelData[0];
                        first.text = dialog.mode === "number" ? i18n.t("Arquivo ###") : "";
                        second.text = "";
                    }
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 10
            rowSpacing: 8
            visible: dialog.mode !== "case"
            FieldCaption { text: dialog.mode === "number" ? i18n.t("Modelo") : i18n.t("Localizar") }
            Field {
                id: first
                Layout.fillWidth: true
                placeholderText: dialog.mode === "number" ? i18n.t("Foto ### (# vira o número)") : i18n.t("texto a trocar")
            }
            FieldCaption {
                text: dialog.mode === "number" ? i18n.t("Começar em") : i18n.t("Substituir por")
            }
            RowLayout {
                Layout.fillWidth: true
                Field {
                    id: second
                    Layout.fillWidth: true
                    visible: dialog.mode === "replace"
                    placeholderText: i18n.t("texto novo (vazio apaga)")
                }
                SpinBox {
                    id: startBox
                    visible: dialog.mode === "number"
                    from: 0
                    to: 999999
                    value: 1
                    editable: true
                    font.family: dialog.ui.typography.ui_family
                }
            }
        }

        Row {
            visible: dialog.mode === "case"
            spacing: 6
            Repeater {
                model: [["title", i18n.t("Cada Palavra")], ["lower", i18n.t("minúsculas")], ["upper", i18n.t("MAIÚSCULAS")]]
                delegate: ActionButton {
                    required property var modelData
                    ui: dialog.ui
                    text: modelData[1]
                    role: dialog.caseMode === modelData[0] ? "accent" : "neutral"
                    onClicked: dialog.caseMode = modelData[0]
                }
            }
        }

        // Prévia
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 200
            radius: dialog.ui.geometry.radius_medium
            color: dialog.ui.alpha("color.surface.view", 0.8)
            border.width: dialog.ui.geometry.border_width
            border.color: dialog.ui.color("color.border.subtle")
            ListView {
                anchors.fill: parent
                anchors.margins: 8
                clip: true
                model: dialog.urls.length
                ScrollBar.vertical: ScrollBar {}
                delegate: RowLayout {
                    required property int index
                    width: ListView.view.width
                    spacing: 8
                    Text {
                        Layout.preferredWidth: (parent.width - 30) / 2
                        text: decodeURIComponent(String(dialog.urls[index]).split("/").pop())
                        elide: Text.ElideMiddle
                        color: dialog.ui.color("color.text.muted")
                        font.family: dialog.ui.typography.ui_family
                        font.pointSize: dialog.ui.typography.small_size_pt + 1
                    }
                    Glyph {
                        path: dialog.ui.glyph("forward")
                        color: dialog.ui.color("color.text.muted")
                        size: 12
                    }
                    Text {
                        Layout.fillWidth: true
                        text: dialog.preview.names[index] || ""
                        elide: Text.ElideMiddle
                        color: dialog.ui.color("color.text.primary")
                        font.family: dialog.ui.typography.ui_family
                        font.pointSize: dialog.ui.typography.small_size_pt + 1
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: dialog.preview.error !== ""
            text: dialog.preview.error
            wrapMode: Text.WordWrap
            color: dialog.ui.color("color.state.negative")
            font.family: dialog.ui.typography.ui_family
            font.pointSize: dialog.ui.typography.small_size_pt + 1
        }
    }
}
