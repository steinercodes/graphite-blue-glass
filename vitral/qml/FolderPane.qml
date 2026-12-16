// Um painel: a visão de arquivos de um FolderModel. No painel dividido, ganha um cabeçalho
// com a pasta dele, e o painel ativo (o que recebe a barra de ferramentas e os atalhos) fica
// marcado. Focar ou clicar num painel o torna ativo.
import QtQuick
import QtQuick.Layouts
import Vitral

FocusScope {
    id: root
    required property var ui
    required property var folder
    required property var tabs
    required property var operations
    required property string viewMode
    required property int zoom
    required property bool showHeader
    readonly property bool active: tabs.activeFolder === folder
    readonly property bool columns: viewMode === "columns"
    // A visão que recebe o foco e os atalhos: a da grade/lista ou a coluna da pasta atual.
    readonly property var view: columns && columnsLoader.item ? columnsLoader.item.fileView : fileView
    signal zoomRequested(int step)

    // Modelo vazio para a grade escondida durante a visão em colunas.
    FolderModel {
        id: emptyFolder
    }

    onActiveFocusChanged: {
        if (activeFocus)
            tabs.setActive(folder);
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Cabeçalho do painel dividido
        Rectangle {
            visible: root.showHeader
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: root.active ? root.ui.alpha("color.surface.active", 0.7) : "transparent"
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 2
                color: root.active ? root.ui.color("color.tint.cyan") : root.ui.color("color.border.subtle")
            }
            Row {
                anchors.left: parent.left
                anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    path: root.ui.glyph(root.folder.isSearch ? "search" : "folder")
                    color: root.active ? root.ui.color("color.tint.cyan") : root.ui.color("color.text.muted")
                    size: 14
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.folder.title
                    color: root.active ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.small_size_pt + 1
                    font.weight: root.active ? Font.DemiBold : Font.Normal
                }
            }
            MouseArea {
                anchors.fill: parent
                onPressed: fileView.forceActiveFocus()
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: root.ui.surface("color.surface.view", "view")
            // O painel inativo fica um pouco apagado, como no Dolphin.
            opacity: root.showHeader && !root.active ? 0.82 : 1

            FileView {
                id: fileView
                anchors.fill: parent
                visible: !root.columns
                enabled: visible
                ui: root.ui
                // Sem modelo enquanto escondida: não cria itens à toa.
                folder: root.columns ? emptyFolder : root.folder
                operations: root.operations
                viewMode: root.columns ? "grid" : root.viewMode
                zoom: root.zoom
                focus: !root.columns
                onZoomRequested: step => root.zoomRequested(step)
            }
            Loader {
                id: columnsLoader
                anchors.fill: parent
                active: root.columns
                focus: root.columns
                sourceComponent: ColumnsView {
                    ui: root.ui
                    folder: root.folder
                    operations: root.operations
                    zoom: root.zoom
                    onZoomRequested: step => root.zoomRequested(step)
                }
            }
            Text {
                anchors.centerIn: parent
                visible: root.view.count === 0 && !root.folder.loading
                width: parent.width - 48
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: root.folder.error !== "" ? root.folder.error
                    : root.folder.query !== "" ? i18n.t("Nada encontrado para “%1”").arg(root.folder.query)
                    : root.folder.isSearch ? i18n.t("Nenhum resultado para “%1”").arg(root.folder.searchText)
                    : root.folder.isTrash ? i18n.t("A lixeira está vazia") : i18n.t("Pasta vazia")
                color: root.folder.error !== "" ? root.ui.color("color.state.negative") : root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
            }
            // Busca em andamento
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 12
                visible: root.folder.isSearch && root.folder.loading
                text: i18n.t("Buscando...")
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt + 1
            }
        }
    }
}
