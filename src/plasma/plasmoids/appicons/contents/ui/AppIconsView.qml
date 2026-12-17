pragma ComponentBehavior: Bound

import QtQuick
import org.kde.draganddrop as DragDrop
import "Tray.js" as Tray

// A bandeja na barra, como a do Windows: os itens à vista, na ordem da pessoa, e a seta que abre
// o painel com os escondidos. Um ícone solto aqui fica na barra, na posição em que caiu; um ícone
// da barra solto na seta vai para dentro da bandeja. Quem vem do painel cai sempre na barra (na seta
// também, que fica logo depois da casa reservada para ele), mesmo com a barra sem ícones, quando a
// seta é tudo o que há. Passar arrastando sobre a seta abre o painel. Só desenha e avisa por sinais:
// quem guarda a ordem é o main.qml.
Item {
    id: view

    // Itens da barra, na ordem (veja TrayIcon.qml).
    property var entries: []
    property int hiddenCount: 0
    property bool hiddenAttention: false
    property bool overflowOpen: false
    property string openKey: ""
    // Posição da marca de soltar durante um arrasto; -1 sem arrasto.
    property real dropX: -1
    // Posição (entre os ícones) onde cai o item arrastado agora; -1 sem arrasto.
    property int dropAt: -1
    // Item do painel sendo arrastado agora (ou null): passando sobre a barra, ela abre espaço antes da seta.
    property var incoming: null
    // Item desta barra sendo arrastado agora (ou null).
    property var carried: null

    signal pressed(var entry, int button, Item anchor)
    signal scrolled(var entry, int delta)
    signal chevronClicked()
    signal chevronHovered()
    signal chevronLeft()
    signal dropped(string key, string place, int index)

    readonly property Style style: Style {}
    readonly property bool dragging: dropX >= 0
    // Casa aberta para quem vem do painel, onde ele vai cair; -1 quando não há.
    readonly property int slotAt: incoming !== null && dragging ? dropAt : -1

    // O item de `uid` entre os da barra (os ícones são achados por ele, não pela posição).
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

    function centers() {
        const list = [];
        for (let i = 0; i < icons.count; i++) {
            const icon = icons.itemAt(i);
            list.push(icon.x + icon.width / 2);
        }
        return list;
    }
    // A chave de cada ícone, na ordem em que estão ("" no de um app que saiu durante o arrasto).
    function iconKeys() {
        const list = [];
        for (let i = 0; i < icons.count; i++) {
            const entry = (icons.itemAt(i) as TrayIcon).entry;
            list.push(entry ? entry.key : "");
        }
        return list;
    }
    // Posição de soltar em `x`, em apps (um app com dois ícones conta uma vez), como `Tray.move` conta.
    function keyAt(x) {
        return Tray.keyIndex(view.iconKeys(), Tray.dropIndex(view.centers(), x));
    }
    // Ids na barra agora, na ordem.
    function shownIds() {
        return view.entries.map(function (entry) { return entry.key; });
    }
    // A seta só recebe ícones da barra: os do painel já estão dentro da bandeja.
    function onChevron(key, x) {
        return chevron.visible && x >= chevron.x && view.shownIds().indexOf(key) !== -1;
    }
    // Para onde vai o item `key` solto em `x`: { place, index }.
    function target(key, x) {
        row.forceLayout();
        if (view.onChevron(key, x)) {
            return { place: "tray", index: Tray.REMEMBERED };
        }
        return { place: "bar", index: view.keyAt(x) };
    }
    function markAt(key, x) {
        row.forceLayout();
        if (view.onChevron(key, x)) {
            return chevron.x;
        }
        return view.edgeAt(Tray.iconStart(view.iconKeys(), view.keyAt(x)));
    }
    // Começo da posição `at` entre os ícones (antes do primeiro, entre dois, depois do último).
    function edgeAt(at) {
        const icon = icons.itemAt(Math.min(at, icons.count - 1));
        return !icon ? 0 : at < icons.count ? icon.x : icon.x + icon.width;
    }
    function follow(key, x) {
        view.dropX = view.markAt(key, x);
        view.dropAt = view.onChevron(key, x) ? -1 : Tray.iconStart(view.iconKeys(), view.keyAt(x));
    }
    function keyOf(event) {
        const source = event.mimeData.source;
        return source && typeof source.trayKey === "string" ? source.trayKey : "";
    }

    implicitWidth: row.implicitWidth
    implicitHeight: 24

    Row {
        id: row
        height: parent.height

        Repeater {
            id: icons
            model: ListModel {
                id: rows
            }

            TrayIcon {
                id: icon

                required property int index
                required property string uid

                entry: view.entryFor(uid)
                open: entry !== null && view.openKey === entry.key
                // Com a casa aberta, os ícones dali em diante andam para a direita.
                transform: Translate {
                    x: view.slotAt >= 0 && icon.index >= view.slotAt ? slot.width : 0
                }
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
            }
        }
        // Espaço da casa aberta (o desenho dela fica fora da fila, na posição em que o item cai).
        Item {
            width: slot.width
            height: 1
        }
        Item {
            id: chevron
            objectName: "chevron"
            visible: view.hiddenCount > 0 || view.dragging || view.overflowOpen
            width: visible ? 22 : 0
            height: 24

            Rectangle {
                anchors.fill: parent
                radius: view.style.radiusSmall
                color: view.overflowOpen || chevronMouse.containsMouse
                       || (view.dragging && view.incoming === null && view.dropX >= chevron.x)
                       ? view.style.active : "transparent"
            }
            Glyph {
                anchors.centerIn: parent
                width: 16
                height: 16
                name: view.overflowOpen ? "chev-down" : "chev-up"
                color: chevronMouse.containsMouse || view.overflowOpen ? view.style.text : view.style.textSecondary
            }
            Rectangle {
                objectName: "hiddenAttention"
                visible: view.hiddenAttention && !view.overflowOpen
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 2
                width: 6
                height: 6
                radius: 3
                color: view.style.accent
            }
            MouseArea {
                id: chevronMouse
                anchors.fill: parent
                hoverEnabled: true
                onClicked: view.chevronClicked()
            }
        }
    }
    // Casa aberta para quem vem do painel, só enquanto ele passa sobre a barra: acesa e vazia, onde
    // ele vai cair. O ícone só aparece na barra depois de solto.
    TrayIcon {
        id: slot
        objectName: "slot"
        visible: view.slotAt >= 0
        width: visible ? implicitWidth : 0
        x: view.slotAt >= 0 ? view.edgeAt(view.slotAt) : 0
        open: true
        enabled: false
    }
    // Marca de onde o ícone vai cair (um ícone da própria barra; quem vem do painel tem a casa).
    Rectangle {
        visible: view.dragging && view.slotAt < 0 && view.dropX < chevron.x
        x: view.dropX - width / 2
        anchors.verticalCenter: parent.verticalCenter
        width: 2
        height: 16
        radius: 1
        color: view.style.accent
    }
    DragDrop.DropArea {
        anchors.fill: parent
        onDragEnter: function (event) {
            if (view.keyOf(event).length === 0) {
                event.ignore();
                return;
            }
            event.accept(Qt.MoveAction);
            view.follow(view.keyOf(event), event.x);
        }
        onDragMove: function (event) {
            const key = view.keyOf(event);
            if (key.length === 0) {
                return;
            }
            view.follow(key, event.x);
            if (view.onChevron(key, event.x)) {
                view.chevronHovered();
            } else {
                view.chevronLeft();
            }
        }
        onDragLeave: {
            view.dropX = -1;
            view.dropAt = -1;
            view.chevronLeft();
        }
        onDrop: function (event) {
            const key = view.keyOf(event);
            const to = view.target(key, event.x);
            view.dropX = -1;
            view.dropAt = -1;
            view.chevronLeft();
            if (key.length === 0) {
                event.ignore();
                return;
            }
            event.accept(Qt.MoveAction);
            view.dropped(key, to.place, to.index);
        }
    }
}
