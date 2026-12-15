// Itens da pasta em grade (ícones em traço ou miniaturas) ou em lista (nome, tamanho, tipo, data).
// Só os itens visíveis são criados: abrir uma pasta com milhares de arquivos não cria milhares
// de delegates.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

FocusScope {
    id: root
    required property var ui
    required property var folder
    required property var operations
    required property string viewMode
    readonly property bool asGrid: viewMode === "grid"
    readonly property var view: asGrid ? grid : list
    readonly property int count: grid.count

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

    function goTo(row) {
        if (row < 0)
            return;
        root.view.currentIndex = row;
        root.folder.select(row, "single");
        root.view.positionViewAtIndex(row, ListView.Contain);
    }

    Keys.onPressed: event => {
        const v = root.view;
        const columns = root.asGrid ? Math.max(1, Math.floor(grid.width / grid.cellWidth)) : 1;
        switch (event.key) {
        case Qt.Key_Left:
            if (root.asGrid) root.moveCurrent(-1, event.modifiers);
            break;
        case Qt.Key_Right:
            if (root.asGrid) root.moveCurrent(1, event.modifiers);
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
            if (root.folder.selectedCount > 0)
                root.folder.activate(root.folder.currentRow);
            break;
        case Qt.Key_Escape:
            root.folder.clearSelection();
            break;
        case Qt.Key_Menu:
            root.operations.contextMenu(root.folder, root.folder.currentRow);
            break;
        default:
            if (event.text.length === 1 && event.text >= " " && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier))) {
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

    // Clique no vazio: limpa a seleção; botão direito abre o menu da pasta.
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.BackButton | Qt.ForwardButton
        onPressed: mouse => {
            root.forceActiveFocus();
            if (mouse.button === Qt.LeftButton)
                root.folder.clearSelection();
            else if (mouse.button === Qt.RightButton)
                root.operations.contextMenu(root.folder, -1);
            else if (mouse.button === Qt.BackButton)
                root.folder.back();
            else if (mouse.button === Qt.ForwardButton)
                root.folder.forward();
        }
    }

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
            visible: thumb.status !== Image.Ready
            path: root.ui.glyph(icon.glyph)
            color: root.ui.color(icon.tint)
            size: icon.size
            stroke: icon.stroke
        }
        Image {
            id: thumb
            anchors.fill: parent
            visible: status === Image.Ready
            source: icon.previewable && icon.size >= 32 ? "image://thumb/" + icon.previewKey : ""
            sourceSize: Qt.size(icon.size * 2, icon.size * 2)
            asynchronous: true
            cache: true
            fillMode: Image.PreserveAspectFit
            smooth: true
            mipmap: true
        }
    }

    GridView {
        id: grid
        anchors.fill: parent
        anchors.margins: 16
        visible: root.asGrid
        clip: true
        model: root.folder
        cellWidth: 116
        cellHeight: 128
        currentIndex: -1
        reuseItems: true
        cacheBuffer: 400
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: false
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        delegate: Item {
            id: cell
            required property int index
            required property string name
            required property string glyph
            required property string tint
            required property string subtitle
            required property bool selected
            required property bool previewable
            required property string previewKey
            required property bool isHidden
            width: grid.cellWidth
            height: grid.cellHeight
            opacity: isHidden ? 0.6 : 1

            Rectangle {
                anchors.fill: parent
                anchors.margins: 4
                radius: root.ui.geometry.radius_medium
                color: cell.selected ? root.ui.color("color.surface.active")
                     : cellArea.containsMouse ? root.ui.alpha("color.surface.active", 0.45) : "transparent"
                border.width: cell.selected ? root.ui.geometry.border_width : 0
                border.color: root.ui.color("color.border.strong")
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
                    size: 48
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
            MouseArea {
                id: cellArea
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onPressed: mouse => {
                    root.forceActiveFocus();
                    grid.currentIndex = cell.index;
                    if (mouse.button === Qt.LeftButton)
                        root.folder.select(cell.index, root.how(mouse.modifiers));
                    else
                        root.operations.contextMenu(root.folder, cell.index);
                }
                onDoubleClicked: mouse => {
                    if (mouse.button === Qt.LeftButton)
                        root.folder.activate(cell.index);
                }
            }
        }
    }

    ListView {
        id: list
        anchors.fill: parent
        anchors.margins: 8
        visible: !root.asGrid
        clip: true
        model: root.folder
        currentIndex: -1
        reuseItems: true
        cacheBuffer: 400
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: false
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        // Cabeçalho clicável: ordena pela coluna; clicar de novo inverte.
        header: Item {
            width: list.width
            height: 28
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 12
                Item { Layout.preferredWidth: 20 }
                Repeater {
                    model: [["Nome", 0, "name"], ["Tamanho", 90, "size"], ["Tipo", 140, "kind"], ["Modificado", 130, "modified"]]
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

        delegate: Rectangle {
            id: line
            required property int index
            required property string name
            required property string glyph
            required property string tint
            required property string sizeText
            required property string kindLabel
            required property string modifiedText
            required property bool selected
            required property bool previewable
            required property string previewKey
            required property bool isHidden
            width: list.width
            height: root.ui.geometry.control_height + 4
            radius: root.ui.geometry.radius_small
            opacity: isHidden ? 0.6 : 1
            color: selected ? root.ui.color("color.surface.active")
                 : lineArea.containsMouse ? root.ui.alpha("color.surface.active", 0.45) : "transparent"

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 12
                ItemIcon {
                    Layout.preferredWidth: 20
                    glyph: line.glyph
                    tint: line.tint
                    previewable: false // miniaturas só na grade: a lista fica leve
                    previewKey: line.previewKey
                    size: 18
                    stroke: 1.6
                }
                Repeater {
                    model: [[line.name, 0], [line.sizeText, 90], [line.kindLabel, 140], [line.modifiedText, 130]]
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
            }
            MouseArea {
                id: lineArea
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onPressed: mouse => {
                    root.forceActiveFocus();
                    list.currentIndex = line.index;
                    if (mouse.button === Qt.LeftButton)
                        root.folder.select(line.index, root.how(mouse.modifiers));
                    else
                        root.operations.contextMenu(root.folder, line.index);
                }
                onDoubleClicked: mouse => {
                    if (mouse.button === Qt.LeftButton)
                        root.folder.activate(line.index);
                }
            }
        }
    }

    // A pasta mudou: volta ao topo e esquece o item atual.
    Connections {
        target: root.folder
        function onUrlChanged() {
            grid.currentIndex = -1;
            list.currentIndex = -1;
            grid.positionViewAtBeginning();
            list.positionViewAtBeginning();
        }
    }
}
