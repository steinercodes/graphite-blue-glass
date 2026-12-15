// Visão em colunas (Ctrl+3), como a do Finder: uma coluna para cada pasta do caminho, do local
// conhecido mais próximo até a atual, e à direita o conteúdo da pasta selecionada. A coluna da
// pasta atual é uma FileView completa (seleção, arrastar, menus, atalhos); as outras só
// navegam: clicar numa pasta abre ela, clicar num arquivo abre a pasta dele com ele selecionado.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Vitral

Item {
    id: root
    required property var ui
    required property var folder
    required property var operations
    required property int zoom
    readonly property alias fileView: current
    readonly property int columnWidth: 230
    signal zoomRequested(int step)

    // Pastas antes da atual (a última parte do caminho é a própria pasta atual).
    readonly property var ancestors: folder.isSearch ? [] : folder.crumbs.slice(0, -1)
    // Uma única pasta selecionada: a coluna da direita mostra o que há nela.
    readonly property var details: folder.details
    // (só se couber ao lado da coluna atual).
    readonly property bool showNext: folder.selectedCount === 1 && folder.isDirAt(folder.currentRow) && width >= 2 * (columnWidth + 1)
    // Colunas de cima que cabem no que sobra; as outras ficam rolando para a esquerda.
    readonly property int ancestorsShown: Math.min(ancestors.length,
        Math.max(0, Math.floor((width - columnWidth - (showNext ? columnWidth + 1 : 0)) / (columnWidth + 1))))

    function sameUrl(a, b) {
        return String(a).replace(/\/$/, "") === String(b).replace(/\/$/, "");
    }

    component Divider: Rectangle {
        Layout.fillHeight: true
        Layout.preferredWidth: root.ui.geometry.border_width
        color: root.ui.color("color.border.subtle")
    }

    // Coluna só de navegação, com o próprio FolderModel.
    component BrowseColumn: ListView {
        id: column
        required property url columnUrl
        property url highlighted
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        reuseItems: true
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        model: FolderModel {
            url: column.columnUrl
        }
        delegate: Rectangle {
            id: entry
            required property int index
            required property string name
            required property url url
            required property bool isDir
            required property string glyph
            required property string tint
            readonly property bool chosen: root.sameUrl(url, column.highlighted)
            width: column.width
            height: Math.max(root.ui.geometry.control_height, 26)
            radius: root.ui.geometry.radius_small
            color: chosen ? root.ui.alpha("color.surface.active", 0.85)
                 : entryArea.containsMouse ? root.ui.alpha("color.surface.active", 0.45) : "transparent"
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 8
                spacing: 8
                Glyph {
                    path: root.ui.glyph(entry.glyph)
                    color: root.ui.color(entry.tint)
                    size: 16
                    stroke: 1.6
                }
                Text {
                    Layout.fillWidth: true
                    text: entry.name
                    elide: Text.ElideMiddle
                    color: entry.chosen ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.small_size_pt + 1
                }
                Glyph {
                    visible: entry.isDir
                    path: root.ui.glyph("chevron")
                    color: root.ui.color("color.text.muted")
                    size: 12
                }
            }
            MouseArea {
                id: entryArea
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                onClicked: mouse => {
                    if (mouse.button === Qt.MiddleButton) {
                        if (entry.isDir)
                            root.folder.openInNewTab(entry.url);
                        return;
                    }
                    // Pasta: passa a ser a atual. Arquivo: abre a pasta dele com ele selecionado.
                    if (entry.isDir)
                        root.folder.setUrl(entry.url);
                    else
                        root.folder.openLocation(entry.url.toString());
                    current.forceActiveFocus();
                }
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // Pastas acima da atual.
        ListView {
            id: strip
            Layout.fillHeight: true
            Layout.preferredWidth: root.ancestorsShown * (root.columnWidth + 1)
            visible: root.ancestorsShown > 0
            orientation: ListView.Horizontal
            boundsBehavior: Flickable.StopAtBounds
            clip: true
            ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
            model: root.ancestors
            onCountChanged: Qt.callLater(positionViewAtEnd)
            onWidthChanged: Qt.callLater(positionViewAtEnd)
            delegate: RowLayout {
                id: slot
                required property int index
                required property var modelData
                width: root.columnWidth + 1
                height: strip.height
                spacing: 0
                BrowseColumn {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    columnUrl: slot.modelData.url
                    highlighted: slot.index + 1 < root.ancestors.length ? root.ancestors[slot.index + 1].url : root.folder.url
                }
                Divider {}
            }
        }

        FileView {
            id: current
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: root.columnWidth
            ui: root.ui
            folder: root.folder
            operations: root.operations
            viewMode: "column"
            zoom: root.zoom
            focus: true
            onZoomRequested: step => root.zoomRequested(step)
        }

        Divider { visible: root.showNext }
        Loader {
            Layout.fillHeight: true
            Layout.preferredWidth: root.columnWidth
            active: root.showNext
            visible: active
            sourceComponent: BrowseColumn {
                columnUrl: root.folder.urlAt(root.folder.currentRow)
            }
        }
    }
}
