// Visualização rápida (Espaço), como o Quick Look: imagem grande pelas miniaturas do KDE
// (fotos, PDFs, vídeos, com os plugins instalados), o começo de arquivos de texto, ou o ícone e
// os detalhes. Setas passam para o item anterior ou seguinte; Enter abre; Espaço ou Esc fecham.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: root
    required property var ui
    required property var folder
    required property var operations
    signal stepRequested(int step)

    readonly property var details: folder.details
    readonly property bool single: folder.selectedCount === 1
    readonly property string text: visible && single && details.textual ? operations.readText(details.url) : ""

    // [[rótulo, valor], ...] -> [rótulo, valor, rótulo, valor, ...] para a grade de 2 colunas.
    function pairs(rows) {
        const out = [];
        for (let i = 0; rows && i < rows.length; ++i)
            out.push(rows[i][0], rows[i][1]);
        return out;
    }

    modal: true
    focus: true
    padding: 0
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    anchors.centerIn: Overlay.overlay
    width: Math.min(parent.width - 80, 980)
    height: Math.min(parent.height - 60, 720)

    Overlay.modal: Rectangle {
        color: Qt.rgba(0, 0, 0, 0.45)
    }

    background: Rectangle {
        radius: root.ui.geometry.radius_large
        color: root.ui.color("color.surface.card_raised")
        border.width: root.ui.geometry.border_width
        border.color: root.ui.color("color.border.strong")
    }

    contentItem: FocusScope {
        focus: true
        Keys.onPressed: event => {
            switch (event.key) {
            case Qt.Key_Space:
            case Qt.Key_Escape:
                root.close();
                break;
            case Qt.Key_Left:
            case Qt.Key_Up:
                root.stepRequested(-1);
                break;
            case Qt.Key_Right:
            case Qt.Key_Down:
                root.stepRequested(1);
                break;
            case Qt.Key_Return:
            case Qt.Key_Enter:
                root.close();
                root.folder.activate(root.folder.currentRow);
                break;
            default:
                return;
            }
            event.accepted = true;
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Glyph {
                    path: root.ui.glyph(root.details.glyph || "file")
                    color: root.ui.color(root.details.tint || "color.text.secondary")
                    size: 20
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Text {
                        Layout.fillWidth: true
                        text: root.details.title || ""
                        elide: Text.ElideMiddle
                        color: root.ui.color("color.text.primary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt + 1
                        font.weight: Font.DemiBold
                    }
                    Text {
                        Layout.fillWidth: true
                        text: root.details.kind || ""
                        elide: Text.ElideRight
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt + 1
                    }
                }
                ActionButton {
                    ui: root.ui
                    text: i18n.t("Abrir")
                    visible: root.single
                    onClicked: {
                        root.close();
                        root.folder.activate(root.folder.currentRow);
                    }
                }
                IconButton {
                    ui: root.ui
                    glyph: "close"
                    tip: i18n.t("Fechar (Espaço)")
                    onClicked: root.close()
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: root.ui.geometry.radius_medium
                color: root.ui.alpha("color.surface.view", 0.8)
                clip: true

                // Imagem (miniatura grande)
                Image {
                    id: picture
                    anchors.fill: parent
                    anchors.margins: 12
                    visible: root.details.previewable === true && status === Image.Ready && implicitWidth > 1
                    source: root.visible && root.single && root.details.previewable ? "image://thumb/" + root.details.previewKey : ""
                    sourceSize: Qt.size(1024, 1024)
                    asynchronous: true
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    mipmap: true
                }
                // Texto
                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 12
                    visible: root.text !== ""
                    TextArea {
                        readOnly: true
                        text: root.text
                        wrapMode: TextEdit.NoWrap
                        color: root.ui.color("color.text.primary")
                        selectionColor: root.ui.color("color.selection.background")
                        selectedTextColor: root.ui.color("color.text.on_selection")
                        font.family: root.ui.typography.mono_family
                        font.pointSize: root.ui.typography.mono_size_pt
                        background: null
                    }
                }
                // Sem prévia: ícone grande e detalhes
                ColumnLayout {
                    anchors.centerIn: parent
                    visible: !picture.visible && root.text === ""
                    spacing: 14
                    Glyph {
                        Layout.alignment: Qt.AlignHCenter
                        path: root.ui.glyph(root.details.glyph || "file")
                        color: root.ui.color(root.details.tint || "color.text.secondary")
                        size: 128
                        stroke: 0.8
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        visible: picture.status === Image.Loading
                        text: i18n.t("Gerando prévia...")
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt + 1
                    }
                    GridLayout {
                        Layout.alignment: Qt.AlignHCenter
                        columns: 2
                        columnSpacing: 16
                        rowSpacing: 6
                        Repeater {
                            model: root.pairs(root.details.rows)
                            delegate: Text {
                                required property var modelData
                                required property int index
                                text: modelData
                                Layout.alignment: index % 2 === 0 ? Qt.AlignRight : Qt.AlignLeft
                                color: index % 2 === 0 ? root.ui.color("color.text.muted") : root.ui.color("color.text.primary")
                                font.family: root.ui.typography.ui_family
                                font.pointSize: root.ui.typography.small_size_pt + 1
                            }
                        }
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: i18n.t("← → outro item · Enter abre · Espaço fecha")
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt
            }
        }
    }
}
