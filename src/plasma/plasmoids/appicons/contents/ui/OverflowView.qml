pragma ComponentBehavior: Bound

import QtQuick
import org.kde.draganddrop as DragDrop
import "Strings.js" as S
import "Tray.js" as Tray

// O painel da seta da bandeja, como o do Windows 11: os itens escondidos numa grade de até cinco
// colunas. Um ícone solto aqui vai para dentro da bandeja, na casa em que caiu; arrastado daqui
// para a barra, volta a aparecer. Só desenha e avisa por sinais.
Item {
    id: view

    property var entries: []
    property string openKey: ""
    // Casa da marca de soltar durante um arrasto; -1 sem arrasto.
    property int dropAt: -1
    // Item deste painel sendo arrastado agora (ou null).
    property var carried: null

    signal pressed(var entry, int button, Item anchor)
    signal scrolled(var entry, int delta)
    signal dropped(string key, int index)

    readonly property Style style: Style {}
    readonly property int cell: 36
    readonly property int columns: Math.max(1, Math.min(5, entries.length))
    readonly property int pad: style.gapTight

    // O item de `uid` entre os do painel (os ícones são achados por ele, não pela posição: um app
    // que muda de estado não refaz os outros).
    function entryFor(uid) {
        return view.entries.find(function (entry) { return (entry.uid || entry.key) === uid; }) ?? null;
    }
    // Durante um arrasto daqui, a fila não muda: tirar o ícone arrastado o destruiria com o arrasto
    // ainda em curso (o QDrag é filho dele, e o `exec` dele roda num laço próprio), e o Plasma
    // poderia cair. A fila alcança a lista quando o arrasto acaba.
    function resync() {
        if (view.carried === null) {
            Tray.sync(rows, view.entries.map(function (entry) { return entry.uid || entry.key; }));
        }
    }
    onEntriesChanged: view.resync()
    onCarriedChanged: view.resync()
    Component.onCompleted: view.resync()

    function keyOf(event) {
        const source = event.mimeData.source;
        return source && typeof source.trayKey === "string" ? source.trayKey : "";
    }
    // A chave de cada ícone, na ordem ("" no de um app que saiu durante o arrasto).
    function iconKeys() {
        const keys = [];
        for (let i = 0; i < icons.count; i++) {
            const entry = (icons.itemAt(i) as TrayIcon).entry;
            keys.push(entry ? entry.key : "");
        }
        return keys;
    }
    // Posição de soltar em apps (um app com dois ícones conta uma vez), como `Tray.move` conta.
    function keyIndexAt(x, y) {
        return Tray.keyIndex(view.iconKeys(), Tray.gridIndex(x - grid.x, y - grid.y, view.cell, view.columns, icons.count));
    }
    // Ícone diante do qual a marca aparece (o primeiro do app; `icons.count` é depois do último).
    function indexAt(x, y) {
        return Tray.iconStart(view.iconKeys(), view.keyIndexAt(x, y));
    }

    implicitWidth: view.entries.length > 0 ? view.columns * view.cell + 2 * view.pad : hint.implicitWidth + 4 * view.pad
    implicitHeight: view.entries.length > 0 ? grid.implicitHeight + 2 * view.pad : 2 * view.cell

    Grid {
        id: grid
        x: view.pad
        y: view.pad
        columns: view.columns

        Repeater {
            id: icons
            model: ListModel {
                id: rows
            }

            TrayIcon {
                id: icon

                required property int index
                required property string uid

                width: view.cell
                height: view.cell
                iconSize: 20
                entry: view.entryFor(uid)
                open: entry !== null && view.openKey === entry.key

                onPressed: function (button) {
                    if (icon.entry) {
                        view.pressed(icon.entry, button, icon);
                    }
                }
                onScrolled: function (delta) {
                    if (icon.entry) {
                        view.scrolled(icon.entry, delta);
                    }
                }
                onDraggingChanged: view.carried = icon.dragging ? icon.entry : null
                // Com a fila parada durante o arrasto, não deve acontecer; se acontecer, o estado não fica preso.
                Component.onDestruction: {
                    if (icon.dragging) {
                        view.carried = null;
                    }
                }

                Rectangle {
                    visible: view.dropAt === icon.index
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: 2
                    height: 20
                    radius: 1
                    color: view.style.accent
                }
                // Depois do último ícone.
                Rectangle {
                    visible: view.dropAt === icons.count && icon.index === icons.count - 1
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: 2
                    height: 20
                    radius: 1
                    color: view.style.accent
                }
            }
        }
    }
    Text {
        id: hint
        objectName: "hint"
        visible: view.entries.length === 0
        anchors.centerIn: parent
        width: Math.min(implicitWidth, 220)
        text: S.t("Arraste ícones da barra para cá")
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
    }
    DragDrop.DropArea {
        anchors.fill: parent
        onDragEnter: function (event) {
            if (view.keyOf(event).length === 0) {
                event.ignore();
                return;
            }
            event.accept(Qt.MoveAction);
            view.dropAt = view.indexAt(event.x, event.y);
        }
        onDragMove: function (event) {
            if (view.keyOf(event).length > 0) {
                view.dropAt = view.indexAt(event.x, event.y);
            }
        }
        onDragLeave: view.dropAt = -1
        onDrop: function (event) {
            const key = view.keyOf(event);
            const at = view.keyIndexAt(event.x, event.y);
            view.dropAt = -1;
            if (key.length === 0) {
                event.ignore();
                return;
            }
            event.accept(Qt.MoveAction);
            view.dropped(key, at);
        }
    }
}
