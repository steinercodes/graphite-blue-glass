// Painel de detalhes: a pasta atual, um item (com miniatura, se houver) ou a seleção; dica de atalhos.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    required property var ui
    required property var folder
    required property var places
    required property var operations
    readonly property var details: folder.details

    signal emptyTrashRequested

    color: ui.surface("color.surface.complementary", "sidebar")

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 14

        // Cartão com o ícone (ou a miniatura) e o nome.
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: card.implicitHeight + 2 * 16
            radius: root.ui.geometry.radius_large
            color: root.ui.alpha("color.surface.card", 0.6)
            border.width: root.ui.geometry.border_width
            border.color: root.ui.color("color.border.subtle")
            ColumnLayout {
                id: card
                anchors.fill: parent
                anchors.margins: 16
                spacing: 6
                Item {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.bottomMargin: 4
                    implicitWidth: preview.visible ? Math.min(card.width, 200) : 56
                    implicitHeight: preview.visible ? Math.min(card.width, 200) * 0.75 : 56
                    Glyph {
                        anchors.centerIn: parent
                        visible: !preview.visible
                        path: root.ui.glyph(root.details.glyph)
                        color: root.ui.color(root.details.tint)
                        size: 56
                        stroke: 1.2
                    }
                    Image {
                        id: preview
                        anchors.fill: parent
                        visible: status === Image.Ready
                        source: root.details.previewable ? "image://thumb/" + root.details.previewKey : ""
                        sourceSize: Qt.size(400, 300)
                        asynchronous: true
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        mipmap: true
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: root.details.title
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    color: root.ui.color("color.text.primary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                    font.weight: Font.DemiBold
                }
                Text {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: root.details.subtitle
                    horizontalAlignment: Text.AlignHCenter
                    color: root.ui.color("color.text.muted")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.small_size_pt
                }
            }
        }

        // Metadados.
        ColumnLayout {
            Layout.fillWidth: true
            visible: root.details.rows.length > 0
            spacing: 8
            Repeater {
                model: root.details.rows
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: modelData[0]
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt
                    }
                    Text {
                        Layout.fillWidth: true
                        text: modelData[1]
                        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                        color: root.ui.color("color.text.secondary")
                        font.family: modelData[0] === i18n.t("Permissões") ? root.ui.typography.mono_family : root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt + 1
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: root.details.hint
            text: root.folder.isTrash
                ? i18n.t("Selecione itens para restaurá-los ao lugar de onde vieram.")
                : i18n.t("Selecione um arquivo ou pasta para visualizar seu conteúdo e metadados.")
            wrapMode: Text.WordWrap
            color: root.ui.color("color.text.secondary")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.small_size_pt + 1
            lineHeight: 1.2
        }

        Item { Layout.fillHeight: true }

        // Ações da lixeira.
        ColumnLayout {
            Layout.fillWidth: true
            visible: root.folder.isTrash
            spacing: 8
            ActionButton {
                Layout.fillWidth: true
                ui: root.ui
                text: i18n.t("Restaurar")
                role: "accent"
                enabled: root.folder.selectedCount > 0
                onClicked: root.operations.restore(root.folder.selectedUrls())
            }
            ActionButton {
                Layout.fillWidth: true
                ui: root.ui
                text: i18n.t("Esvaziar a lixeira")
                role: "destructive"
                enabled: root.places.trashCount > 0
                onClicked: root.emptyTrashRequested()
            }
        }

        // Dica de atalhos, com as teclas em fonte monoespaçada.
        Flow {
            Layout.fillWidth: true
            visible: !root.folder.isTrash
            spacing: 4
            Text {
                text: i18n.t("Dica: Use")
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt
                height: 20
                verticalAlignment: Text.AlignVCenter
            }
            Repeater {
                model: ["Ctrl+C", "Ctrl+X", "Ctrl+V", "Ctrl+Z", "F2"]
                delegate: Rectangle {
                    required property string modelData
                    width: key.implicitWidth + 10
                    height: 20
                    radius: 4
                    color: root.ui.color("color.surface.active")
                    Text {
                        id: key
                        anchors.centerIn: parent
                        text: parent.modelData
                        color: root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.mono_family
                        font.pointSize: root.ui.typography.small_size_pt
                    }
                }
            }
        }
    }
}
