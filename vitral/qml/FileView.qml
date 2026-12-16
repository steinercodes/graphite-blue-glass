// Itens da pasta em grade (ícones em traço ou miniaturas) ou em lista (nome, tamanho, tipo, data).
// Só os itens visíveis são criados: abrir uma pasta com milhares de arquivos não cria milhares
// de delegates.
//
// Mouse, como no Dolphin: arrastar no vazio seleciona por retângulo (Ctrl soma); arrastar um
// item leva a seleção para outra pasta, painel, local ou aplicativo; soltar aqui pergunta
// mover/copiar/vincular (Shift move, Ctrl copia, Ctrl+Shift vincula). O botão do meio abre a
// pasta numa aba nova; Ctrl+roda muda o zoom.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

FocusScope {
    id: root
    required property var ui
    required property var folder
    required property var operations
    required property string viewMode
    required property int zoom
    readonly property bool asGrid: viewMode === "grid"
    // "column": a coluna da pasta atual na visão em colunas (só o nome, sem cabeçalho).
    readonly property bool compact: viewMode === "column"
    readonly property var view: asGrid ? grid : list
    readonly property int count: grid.count
    signal zoomRequested(int step)
    signal previewRequested

    // Tamanhos por nível de zoom (0 a 4).
    readonly property var gridIcons: [32, 48, 64, 96, 128]
    readonly property var listIcons: [16, 18, 22, 28, 32]
    readonly property int gridIcon: gridIcons[zoom]
    readonly property int listIcon: listIcons[zoom]
    readonly property int listRow: Math.max(ui.geometry.control_height + 4, listIcon + 12)

    // Digitar para achar: letras digitadas em sequência levam ao primeiro nome que começa com elas.
    property string typed: ""
    Timer {
        id: typedReset
        interval: 900
        onTriggered: root.typed = ""
    }

    function how(modifiers) {
        if (modifiers & Qt.ControlModifier)
            return "toggle";
        if (modifiers & Qt.ShiftModifier)
            return "range";
        return "single";
    }

    function moveCurrent(step, modifiers) {
        const v = root.view;
        if (v.count === 0)
            return;
        const start = v.currentIndex < 0 ? 0 : v.currentIndex + step;
        const next = Math.max(0, Math.min(v.count - 1, start));
        v.currentIndex = next;
        root.folder.select(next, (modifiers & Qt.ShiftModifier) ? "extend" : "single");
        v.positionViewAtIndex(next, ListView.Contain);
    }

    // Item anterior ou seguinte (visualização rápida).
    function stepSelection(step) {
        moveCurrent(step, 0);
    }

    function goTo(row) {
        if (row < 0)
            return;
        root.view.currentIndex = row;
        root.folder.select(row, "single");
        root.view.positionViewAtIndex(row, ListView.Contain);
    }

    // Rolagem pela roda (as visões não são arrastáveis: arrastar seleciona ou leva itens).
    function scrollBy(dy) {
        const v = root.view;
        const top = v.originY - v.topMargin;
        const bottom = v.originY + v.contentHeight + v.bottomMargin - v.height;
        v.contentY = Math.max(top, Math.min(v.contentY - dy, bottom));
    }

    Keys.onPressed: event => {
        const v = root.view;
        const columns = root.asGrid ? Math.max(1, Math.floor(grid.width / grid.cellWidth)) : 1;
        switch (event.key) {
        case Qt.Key_Left:
            if (root.asGrid)
                root.moveCurrent(-1, event.modifiers);
            else if (root.compact)
                root.folder.up();
            break;
        case Qt.Key_Right:
            if (root.asGrid)
                root.moveCurrent(1, event.modifiers);
            else if (root.compact && root.folder.selectedCount === 1 && root.folder.isDirAt(root.folder.currentRow))
                root.folder.activate(root.folder.currentRow);
            break;
        case Qt.Key_Up:
            root.moveCurrent(-columns, event.modifiers);
            break;
        case Qt.Key_Down:
            root.moveCurrent(columns, event.modifiers);
            break;
        case Qt.Key_PageUp:
            root.moveCurrent(-columns * 5, event.modifiers);
            break;
        case Qt.Key_PageDown:
            root.moveCurrent(columns * 5, event.modifiers);
            break;
        case Qt.Key_Home:
            root.goTo(0);
            break;
        case Qt.Key_End:
            root.goTo(v.count - 1);
            break;
        case Qt.Key_Return:
        case Qt.Key_Enter:
            if (root.folder.selectedCount === 0)
                break;
            if (event.modifiers & Qt.ControlModifier) {
                if (root.folder.isDirAt(root.folder.currentRow))
                    root.folder.openInNewTab(root.folder.urlAt(root.folder.currentRow));
            } else {
                root.folder.activate(root.folder.currentRow);
            }
            break;
        case Qt.Key_Space:
            if (root.typed !== "") {
                root.typed += " ";
                typedReset.restart();
            } else if (root.folder.selectedCount > 0) {
                root.previewRequested();
            }
            break;
        case Qt.Key_Escape:
            root.folder.clearSelection();
            break;
        case Qt.Key_Menu:
            root.operations.contextMenu(root.folder, root.folder.currentRow);
            break;
        default:
            if (event.text.length === 1 && event.text > " " && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier))) {
                root.typed += event.text;
                typedReset.restart();
                const found = root.folder.findPrefix(root.typed, root.typed.length === 1 ? v.currentIndex + 1 : v.currentIndex);
                root.goTo(found);
                break;
            }
            return;
        }
        event.accepted = true;
    }

    WheelHandler {
        target: null
        onWheel: event => {
            if (event.modifiers & Qt.ControlModifier) {
                root.zoomRequested(event.angleDelta.y > 0 ? 1 : -1);
                return;
            }
            // Touchpad manda pixels; roda manda passos de 120 (3 linhas de ~40 px cada).
            root.scrollBy(event.pixelDelta.y !== 0 ? event.pixelDelta.y : event.angleDelta.y / 120 * 120);
        }
    }

    // --- Arrastar ------------------------------------------------------------------
    // Item invisível que leva os dados do arraste (URLs no formato text/uri-list, que o Dolphin,
    // o navegador e os outros apps entendem).
    Item {
        id: dragProxy
        width: 1
        height: 1
        property var urls: []
        Drag.dragType: Drag.Automatic
        Drag.supportedActions: Qt.CopyAction | Qt.MoveAction | Qt.LinkAction
        Drag.proposedAction: Qt.MoveAction
        Drag.mimeData: ({ "text/uri-list": urls.map(u => u.toString()).join("\r\n") })
        Drag.onDragFinished: {
            x = 0;
            y = 0;
        }
    }

    function startDrag(source) {
        if (dragProxy.Drag.active)
            return;
        const urls = root.folder.selectedUrls();
        if (urls.length === 0)
            return;
        source.grabToImage(result => {
            dragProxy.urls = urls;
            dragProxy.Drag.imageSource = result.url;
            dragProxy.Drag.hotSpot = Qt.point(source.width / 2, source.height / 2);
            dragProxy.Drag.active = true;
        }, Qt.size(source.width, source.height));
    }

    // Soltar no vazio: para a pasta do painel.
    DropArea {
        anchors.fill: parent
        enabled: !root.folder.isSearch
        onDropped: drop => {
            if (drop.hasUrls) {
                root.operations.drop(drop.urls, root.folder.url);
                drop.accept(Qt.CopyAction);
            }
        }
    }

    // --- Seleção por retângulo -----------------------------------------------------
    // Linhas cujas células cruzam o retângulo (coordenadas do conteúdo da visão).
    function rowsIn(x1, y1, x2, y2) {
        const rows = [];
        if (root.asGrid) {
            const cw = grid.cellWidth, ch = grid.cellHeight;
            const columns = Math.max(1, Math.floor(grid.width / cw));
            const c1 = Math.max(0, Math.floor(x1 / cw)), c2 = Math.min(columns - 1, Math.floor(x2 / cw));
            const r1 = Math.max(0, Math.floor(y1 / ch)), r2 = Math.floor(y2 / ch);
            if (x1 >= columns * cw)
                return rows;
            for (let r = r1; r <= r2; ++r)
                for (let c = c1; c <= c2; ++c)
                    if (r * columns + c < grid.count)
                        rows.push(r * columns + c);
        } else {
            const first = list.originY + (list.headerItem ? list.headerItem.height : 0);
            const r1 = Math.max(0, Math.floor((y1 - first) / root.listRow));
            const r2 = Math.min(list.count - 1, Math.floor((y2 - first) / root.listRow));
            for (let r = r1; r <= r2; ++r)
                rows.push(r);
        }
        return rows;
    }

    MouseArea {
        id: background
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.BackButton | Qt.ForwardButton
        property point origin
        property bool banding: false
        property var baseRows: []
        onPressed: mouse => {
            root.forceActiveFocus();
            if (mouse.button === Qt.LeftButton) {
                const v = root.view;
                origin = mapToItem(v.contentItem, mouse.x, mouse.y);
                baseRows = (mouse.modifiers & Qt.ControlModifier) ? root.folder.selectedRows() : [];
                if (!(mouse.modifiers & Qt.ControlModifier))
                    root.folder.clearSelection();
            } else if (mouse.button === Qt.RightButton) {
                root.operations.contextMenu(root.folder, -1);
            } else if (mouse.button === Qt.BackButton) {
                root.folder.back();
            } else if (mouse.button === Qt.ForwardButton) {
                root.folder.forward();
            }
        }
        onPositionChanged: mouse => {
            if (!(pressedButtons & Qt.LeftButton))
                return;
            // Perto das bordas, rola junto.
            if (mouse.y < 24)
                root.scrollBy(12);
            else if (mouse.y > height - 24)
                root.scrollBy(-12);
            const v = root.view;
            const here = mapToItem(v.contentItem, mouse.x, mouse.y);
            banding = banding || Math.abs(here.x - origin.x) > 4 || Math.abs(here.y - origin.y) > 4;
            if (!banding)
                return;
            const rect = Qt.rect(Math.min(origin.x, here.x), Math.min(origin.y, here.y), Math.abs(here.x - origin.x), Math.abs(here.y - origin.y));
            const topLeft = v.contentItem.mapToItem(background, rect.x, rect.y);
            band.x = Math.max(0, topLeft.x);
            band.y = Math.max(0, topLeft.y);
            band.width = Math.min(width, topLeft.x + rect.width) - band.x;
            band.height = Math.min(height, topLeft.y + rect.height) - band.y;
            const inside = root.rowsIn(rect.x, rect.y, rect.x + rect.width, rect.y + rect.height);
            root.folder.selectRows(baseRows.concat(inside), false);
        }
        onReleased: banding = false
        onCanceled: banding = false
    }

    // --- Ícone ---------------------------------------------------------------------
    component ItemIcon: Item {
        id: icon
        required property string glyph
        required property string tint
        required property bool previewable
        required property string previewKey
        property real size: 48
        property real stroke: 1.2
        implicitWidth: size
        implicitHeight: size
        Glyph {
            anchors.centerIn: parent
            visible: !thumb.visible
            path: root.ui.glyph(icon.glyph)
            color: root.ui.color(icon.tint)
            size: icon.size
            stroke: icon.stroke
        }
        Image {
            id: thumb
            anchors.fill: parent
            visible: status === Image.Ready && implicitWidth > 1 // 1 px: sem miniatura
            source: icon.previewable && icon.size >= 32 ? "image://thumb/" + icon.previewKey : ""
            sourceSize: Qt.size(icon.size * 2, icon.size * 2)
            asynchronous: true
            cache: true
            fillMode: Image.PreserveAspectFit
            smooth: true
            mipmap: true
        }
    }

    // Comportamento comum de um item (célula da grade ou linha da lista): seleção, menu,
    // abrir, arrastar e soltar dentro de uma pasta.
    component ItemArea: MouseArea {
        id: area
        required property int row
        required property bool selected
        required property bool isDir
        required property url itemUrl
        required property Item visual
        property bool dropHover: false
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        drag.target: dragProxy
        drag.threshold: 8
        property bool deferSelect: false
        onPressed: mouse => {
            root.forceActiveFocus();
            root.view.currentIndex = row;
            if (mouse.button === Qt.LeftButton) {
                // Num item já selecionado, sem modificador, a seleção só vira "só este" ao
                // soltar: assim dá para arrastar vários itens.
                deferSelect = selected && !(mouse.modifiers & (Qt.ControlModifier | Qt.ShiftModifier));
                if (!deferSelect)
                    root.folder.select(row, root.how(mouse.modifiers));
            } else if (mouse.button === Qt.RightButton) {
                root.operations.contextMenu(root.folder, row);
            }
        }
        onPositionChanged: {
            if (drag.active)
                root.startDrag(visual);
        }
        onClicked: mouse => {
            if (mouse.button === Qt.LeftButton && deferSelect)
                root.folder.select(row, "single");
            else if (mouse.button === Qt.MiddleButton && isDir)
                root.folder.openInNewTab(itemUrl);
            deferSelect = false;
        }
        onDoubleClicked: mouse => {
            if (mouse.button === Qt.LeftButton)
                root.folder.activate(row);
        }
        DropArea {
            anchors.fill: parent
            enabled: area.isDir && !root.folder.isTrash
            onEntered: area.dropHover = true
            onExited: area.dropHover = false
            onDropped: drop => {
                area.dropHover = false;
                if (drop.hasUrls) {
                    root.operations.drop(drop.urls, area.itemUrl);
                    drop.accept(Qt.CopyAction);
                }
            }
        }
    }

    GridView {
        id: grid
        anchors.fill: parent
        anchors.margins: 16
        visible: root.asGrid
        interactive: false
        clip: true
        model: root.folder
        cellWidth: Math.max(108, root.gridIcon + 60)
        cellHeight: root.gridIcon + 80
        currentIndex: -1
        reuseItems: true
        cacheBuffer: 400
        keyNavigationEnabled: false
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        delegate: Item {
            id: cell
            required property int index
            required property string name
            required property url url
            required property bool isDir
            required property string glyph
            required property string tint
            required property string subtitle
            required property bool selected
            required property bool previewable
            required property string previewKey
            required property bool isHidden
            required property string vcs
            width: grid.cellWidth
            height: grid.cellHeight
            opacity: isHidden ? 0.6 : 1

            Rectangle {
                id: cellBox
                anchors.fill: parent
                anchors.margins: 4
                radius: root.ui.geometry.radius_medium
                color: cellArea.dropHover ? root.ui.alpha("color.selection.background", 0.3)
                     : cell.selected ? root.ui.color("color.surface.active")
                     : cellArea.containsMouse ? root.ui.alpha("color.surface.active", 0.45) : "transparent"
                border.width: cell.selected || cellArea.dropHover ? root.ui.geometry.border_width : 0
                border.color: cellArea.dropHover ? root.ui.color("color.selection.background") : root.ui.color("color.border.strong")
            }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 4
                ItemIcon {
                    Layout.alignment: Qt.AlignHCenter
                    glyph: cell.glyph
                    tint: cell.tint
                    previewable: cell.previewable
                    previewKey: cell.previewKey
                    size: root.gridIcon
                    stroke: root.gridIcon >= 64 ? 1.0 : 1.2
                    VcsBadge {
                        ui: root.ui
                        vcsState: cell.vcs
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: cell.name
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    color: root.ui.color("color.text.primary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.small_size_pt + 1
                }
                Text {
                    Layout.fillWidth: true
                    text: cell.subtitle
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    color: root.ui.color("color.text.muted")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.small_size_pt
                }
                Item { Layout.fillHeight: true }
            }
            ItemArea {
                id: cellArea
                row: cell.index
                selected: cell.selected
                isDir: cell.isDir
                itemUrl: cell.url
                visual: cellBox
            }
        }
    }

    ListView {
        id: list
        anchors.fill: parent
        anchors.margins: 8
        visible: !root.asGrid
        interactive: false
        clip: true
        model: root.folder
        currentIndex: -1
        reuseItems: true
        cacheBuffer: 400
        keyNavigationEnabled: false
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        // Cabeçalho clicável: ordena pela coluna; clicar de novo inverte. Não há na coluna.
        header: root.compact ? null : listHeader

        delegate: Rectangle {
            id: line
            required property int index
            required property string name
            required property url url
            required property bool isDir
            required property string glyph
            required property string tint
            required property string sizeText
            required property string kindLabel
            required property string modifiedText
            required property bool selected
            required property bool previewable
            required property string previewKey
            required property bool isHidden
            required property string vcs
            width: list.width
            height: root.listRow
            radius: root.ui.geometry.radius_small
            opacity: isHidden ? 0.6 : 1
            color: lineArea.dropHover ? root.ui.alpha("color.selection.background", 0.3)
                 : selected ? root.ui.color("color.surface.active")
                 : lineArea.containsMouse ? root.ui.alpha("color.surface.active", 0.45) : "transparent"

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 12
                ItemIcon {
                    Layout.preferredWidth: root.listIcon + 2
                    glyph: line.glyph
                    tint: line.tint
                    previewable: line.previewable && root.listIcon >= 28 // miniaturas só nos zooms maiores
                    previewKey: line.previewKey
                    size: root.listIcon
                    stroke: 1.6
                    VcsBadge {
                        ui: root.ui
                        vcsState: line.vcs
                        small: true
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                    }
                }
                Repeater {
                    model: root.compact ? [[line.name, 0]] : [[line.name, 0], [line.sizeText, 90], [line.kindLabel, 140], [line.modifiedText, 130]]
                    delegate: Text {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: index === 0
                        Layout.preferredWidth: modelData[1]
                        text: modelData[0]
                        elide: Text.ElideRight
                        color: index === 0 ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: index === 0 ? root.ui.typography.ui_size_pt : root.ui.typography.small_size_pt + 1
                    }
                }
                Glyph {
                    visible: root.compact && line.isDir
                    path: root.ui.glyph("chevron")
                    color: root.ui.color("color.text.muted")
                    size: 12
                }
            }
            ItemArea {
                id: lineArea
                row: line.index
                selected: line.selected
                isDir: line.isDir
                itemUrl: line.url
                visual: line
            }
        }
    }

    Component {
        id: listHeader
        Item {
            width: list.width
            height: 28
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 12
                Item { Layout.preferredWidth: root.listIcon + 2 }
                Repeater {
                    model: [[i18n.t("Nome"), 0, "name"], [i18n.t("Tamanho"), 90, "size"], [i18n.t("Tipo"), 140, "kind"], [i18n.t("Modificado"), 130, "modified"]]
                    delegate: Text {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: index === 0
                        Layout.preferredWidth: modelData[1]
                        text: modelData[0] + (root.folder.sortKey === modelData[2] ? (root.folder.sortDescending ? " ↓" : " ↑") : "")
                        color: root.folder.sortKey === modelData[2] ? root.ui.color("color.text.secondary") : root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.folder.setSort(modelData[2])
                        }
                    }
                }
            }
        }
    }

    // Retângulo de seleção, acima dos itens (mesmas coordenadas do fundo, que ocupa tudo).
    Rectangle {
        id: band
        visible: background.banding
        color: root.ui.alpha("color.selection.background", 0.18)
        border.width: root.ui.geometry.border_width
        border.color: root.ui.color("color.selection.background")
        radius: 2
        z: 10
    }

    // A pasta mudou: volta ao topo e esquece o item atual. Seleção feita pelo app (voltar para
    // a pasta de cima, item criado, "mostrar na pasta"): rola até ela.
    Connections {
        target: root.folder
        function onRevealRequested(row) {
            root.view.currentIndex = row;
            root.view.positionViewAtIndex(row, ListView.Contain);
        }
        function onUrlChanged() {
            grid.currentIndex = -1;
            list.currentIndex = -1;
            grid.positionViewAtBeginning();
            list.positionViewAtBeginning();
        }
    }
}
