pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.workspace.dbus as DBus
import org.kde.plasma.private.systemtray as SystemTray
import org.kde.plasma.private.clipboard as Clipboard
import "Settings.js" as Settings
import "Strings.js" as S
import "Tray.js" as Tray

// A bandeja do Matiz, como a do Windows: os apps em segundo plano (StatusNotifierItem) e dois itens
// do Matiz (Área de transferência e KDE Connect) ficam na barra ou dentro do painel da seta, e a
// pessoa arrasta cada um de um lugar para o outro; a escolha fica nas listas `barItems` e
// `trayItems` da configuração do widget. O modelo dos apps é o da bandeja do Plasma
// (`org.kde.plasma.private.systemtray`) e o histórico da área de transferência é o do Klipper
// (`org.kde.plasma.private.clipboard`): os dois são módulos privados do Plasma, verificados no
// 6.8.4, e o Klipper (com o Meta+V e o histórico gravado) passa a viver aqui, como vivia no applet
// da área de transferência. Clique: o app abre; botão do meio: a ação secundária dele; direito: o
// menu, desenhado aqui; roda: o app decide.
PlasmoidItem {
    id: root

    // Itens presentes mudaram (app abriu, fechou, mudou de estado): refaz a arrumação.
    property int revision: 0
    property string menuKey: ""
    property string menuSource: ""
    property string menuPath: ""
    // Níveis abertos do menu: { id, title, rows }. Num item do Matiz, um nível só, com as ações dele.
    property var menuStack: []
    property var pending: null
    // Ids já mandados para esconder na bandeja do Plasma (sem protótipo: um Id "constructor" é só
    // um Id).
    property var hidden: Object.create(null)
    // O script de esconder contou zero bandejas do Plasma: não há o que esconder nesta sessão.
    property bool plasmaTrayGone: false
    // Soltura à espera de o arrasto terminar: { key, where, index } ou null.
    property var queued: null
    property bool kdeConnectInstalled: false

    readonly property var builtins: kdeConnectInstalled ? [clipboardEntry, kdeConnectEntry] : [clipboardEntry]
    // Os itens presentes: `list` na ordem em que chegaram e `map` de cada chave para os itens dela.
    // Apps com o mesmo Id (os do Electron costumam usar "chrome_status_icon_1") aparecem todos e
    // vão juntos para a barra ou para a bandeja, como na bandeja do Plasma, que também guarda a
    // escolha pelo Id.
    readonly property var present: {
        root.revision; // qmllint disable confusing-expression-statement
        const map = Object.create(null);
        const list = [];
        const add = function (entry) {
            if (map[entry.key] === undefined) {
                map[entry.key] = [];
            }
            map[entry.key].push(entry);
            list.push(entry);
        };
        for (let i = 0; i < sniEntries.count; i++) {
            const entry = sniEntries.objectAt(i);
            if (entry && entry.source.length > 0 && entry.key.length > 0) {
                add(entry);
            }
        }
        root.builtins.forEach(add);
        return { map: map, list: list };
    }
    readonly property var arranged: Tray.arrange(root.present.list,
                                                 Plasmoid.configuration.barItems, // qmllint disable missing-property
                                                 Plasmoid.configuration.trayItems) // qmllint disable missing-property
    readonly property var barEntries: root.entriesOf(arranged.bar)
    readonly property var trayEntries: root.entriesOf(arranged.tray)
    readonly property bool trayAttention: trayEntries.some(function (entry) {
        return entry.status === Tray.NEEDS_ATTENTION;
    })

    preferredRepresentation: fullRepresentation

    component Entry: QtObject {
        // Chave na configuração (Tray.keyFor do Id) e identidade do item na tela (a fonte do app;
        // a chave, num item do Matiz). O Id de verdade vai para a bandeja do Plasma.
        property string key: ""
        property string uid: key
        property string rawId: ""
        property string source: ""
        property int status: Tray.ACTIVE
        property var icon: ""
        property var attentionIcon: ""
        property string title: ""
        property string subtitle: ""
        property bool isMenu: false
        property bool builtin: false
        property string glyph: ""
    }

    Entry {
        id: clipboardEntry
        key: Tray.CLIPBOARD
        title: S.t("Área de transferência")
        subtitle: clipboardHistory.count > 0 ? clipboardHistory.currentText.slice(0, 80) : ""
        builtin: true
        glyph: "clipboard"
    }
    Entry {
        id: kdeConnectEntry
        key: Tray.KDECONNECT
        title: S.t("KDE Connect")
        builtin: true
        glyph: "phone"
    }

    SystemTray.StatusNotifierModel {
        id: apps
    }
    Instantiator {
        id: sniEntries
        model: apps
        delegate: Entry {
            required property var model

            key: Tray.keyFor(model.Id ?? "")
            rawId: model.Id ?? ""
            uid: model.DataEngineSource ?? ""
            source: model.DataEngineSource ?? ""
            status: Number(model.Status ?? 0)
            icon: model.Icon || model.IconName || ""
            attentionIcon: model.AttentionIcon || model.AttentionIconName || ""
            title: model.ToolTipTitle || model.Title || model.Id || ""
            subtitle: model.ToolTipSubTitle ?? ""
            isMenu: model.ItemIsMenu === true
            onKeyChanged: root.revision++
            onSourceChanged: root.revision++
            onStatusChanged: root.revision++
        }
        onObjectAdded: {
            root.revision++;
            hideTimer.restart();
        }
        onObjectRemoved: root.revision++
    }
    Clipboard.HistoryModel {
        id: clipboardHistory
    }
    // Cria o Klipper do Plasma (atalhos como o Meta+V, o serviço org.kde.klipper e o histórico
    // gravado em disco), como fazia o applet da área de transferência.
    Clipboard.KlipperInterface {
        id: klipper
    }
    TrayClient {
        id: client
        // App sem Activate (comum nos que só têm menu): abre o menu, como a bandeja do Plasma.
        onFailed: function (member, source) {
            if (member === "Activate" && root.pending && root.pending.source === source) {
                root.openMenu(root.pending.entry, root.pending.anchor);
            }
        }
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    Component.onCompleted: {
        // KDE Connect instalado: o serviço dele pode ser ativado pelo D-Bus.
        DBus.SessionBus.asyncCall({ service: "org.freedesktop.DBus", path: "/org/freedesktop/DBus",
                                    iface: "org.freedesktop.DBus", member: "ListActivatableNames", arguments: [] },
                                  function (reply) {
                                      const names = Tray.list(reply.value) || [];
                                      root.kdeConnectInstalled = names.indexOf("org.kde.kdeconnect") !== -1;
                                  },
                                  function (reply) {
                                      console.warn("Matiz: sem a lista de serviços do D-Bus; o KDE Connect fica de fora:",
                                                   reply.error ? reply.error.message : "");
                                  });
    }

    // Enquanto a bandeja do Plasma existir na barra, os apps mostrados aqui ficam escondidos nela,
    // para não aparecerem duas vezes. Um app por vez é mandado só uma vez por sessão; o script não
    // muda nada se o app já estiver escondido. Ele devolve quantas bandejas do Plasma achou: sem
    // nenhuma (o layout do Matiz), não roda mais nesta sessão.
    Timer {
        id: hideTimer
        interval: 1500
        onTriggered: {
            if (root.plasmaTrayGone) {
                return;
            }
            const fresh = root.present.list.filter(function (entry) {
                return !entry.builtin && Tray.validId(entry.rawId) && root.hidden[entry.rawId] !== true;
            }).map(function (entry) {
                return entry.rawId;
            }).filter(function (id, at, all) {
                return all.indexOf(id) === at;
            });
            const script = Tray.hideScript(fresh);
            if (script.length === 0) {
                return;
            }
            fresh.forEach(function (id) {
                root.hidden[id] = true;
            });
            DBus.SessionBus.asyncCall({ service: "org.kde.plasmashell", path: "/PlasmaShell",
                                        iface: "org.kde.PlasmaShell", member: "evaluateScript",
                                        arguments: [new DBus.string(script)] },
                                      function (reply) {
                                          root.plasmaTrayGone = String(Tray.unwrap(reply.value) ?? "").trim() === "0";
                                      },
                                      function (reply) {
                                          console.warn("Matiz: a bandeja não escondeu", fresh.join(", "),
                                                       reply.error ? reply.error.message : "");
                                      });
        }
    }
    // Arrastando sobre a seta: o painel abre depois de um instante, como no Windows.
    Timer {
        id: hoverOpen
        interval: 400
        onTriggered: root.openOverflow()
    }

    // Um item arrastado (da barra ou do painel), enquanto o arrasto não termina.
    readonly property bool carrying: (root.bar() !== null && root.bar().carried !== null) || overflowView.carried !== null
    onCarryingChanged: {
        if (!carrying) {
            hoverOpen.stop();
            Qt.callLater(root.flush);
        }
    }
    // A soltura chega com o arrasto ainda em curso, e guardar a nova ordem refaz os ícones, o
    // arrastado junto. Por isso ela espera o arrasto terminar para valer.
    function queue(key, where, index) {
        root.queued = { key: key, where: where, index: index };
        if (!root.carrying) {
            Qt.callLater(root.flush);
        }
    }
    function flush() {
        const next = root.queued;
        if (next === null || root.carrying) {
            return;
        }
        root.queued = null;
        root.place(next.key, next.where, next.index);
        // O último item saiu do painel da seta: não sobra nada para mostrar nele.
        if (root.trayEntries.length === 0) {
            overflow.visible = false;
        }
    }
    // Os itens das chaves `keys`, na ordem; uma chave pode ter mais de um app (o mesmo Id).
    function entriesOf(keys) {
        return keys.reduce(function (all, key) {
            return all.concat(root.present.map[key] || []);
        }, []);
    }
    // Guarda onde o item `key` foi solto.
    function place(key, where, index) {
        const next = Tray.move({ bar: Plasmoid.configuration.barItems, // qmllint disable missing-property
                                 tray: Plasmoid.configuration.trayItems }, // qmllint disable missing-property
                               root.arranged, key, where, index);
        Plasmoid.configuration.barItems = next.bar; // qmllint disable missing-property
        Plasmoid.configuration.trayItems = next.tray; // qmllint disable missing-property
    }
    function run(command) {
        root.closePopups();
        launcher.connectSource(command);
    }
    // Um ícone guardado pode ter sido refeito (o app fechou e voltou): aí os popups partem da barra.
    // Um ícone guardado num objeto JavaScript continua "verdadeiro" depois de destruído, mas
    // perde o pai.
    function anchorOr(anchor) {
        return anchor && anchor.parent ? anchor : root.bar();
    }
    function point(anchor) {
        const item = root.anchorOr(anchor);
        if (!item) {
            return { x: 0, y: 0 };
        }
        const global = item.mapToGlobal(item.width / 2, item.height);
        return { x: Math.round(global.x), y: Math.round(global.y) };
    }
    // O popup fechou agora mesmo, pelo clique que chega neste instante: com hideOnWindowDeactivate,
    // o clique no ícone que abriu o popup primeiro o esconde, e sem isso o reabriria.
    function justClosed(dialog) {
        return Date.now() - dialog.hiddenAt < 250;
    }
    function bar() {
        return root.fullRepresentationItem as AppIconsView;
    }
    function openOverflow() {
        const view = root.bar();
        if (!view || overflow.visible) {
            return;
        }
        hoverOpen.stop();
        overflow.visualParent = view;
        overflow.visible = true;
        overflow.requestActivate();
    }
    function closePopups() {
        menu.visible = false;
        clipboardPopup.visible = false;
        overflow.visible = false;
    }

    function press(entry, button, anchor) {
        if (entry.builtin) {
            if (button === Qt.RightButton) {
                root.openMenu(entry, anchor);
            } else if (button === Qt.LeftButton && entry.key === Tray.CLIPBOARD) {
                // Clicar de novo no ícone fecha o histórico.
                if (clipboardPopup.visible) {
                    clipboardPopup.visible = false;
                } else if (!root.justClosed(clipboardPopup)) {
                    root.openClipboard(anchor);
                }
            } else if (button === Qt.LeftButton && entry.key === Tray.KDECONNECT) {
                root.run("kstart -- kdeconnect-app");
            }
            return;
        }
        const at = root.point(anchor);
        if (button === Qt.RightButton || (button === Qt.LeftButton && entry.isMenu)) {
            root.openMenu(entry, anchor);
        } else if (button === Qt.MiddleButton) {
            client.secondaryActivate(entry.source, at.x, at.y);
        } else {
            root.pending = { source: entry.source, entry: entry, anchor: anchor };
            client.activate(entry.source, at.x, at.y);
        }
    }
    function openClipboard(anchor) {
        // Primeiro o histórico, depois o menu fecha: assim o painel da seta, se ele partiu de lá,
        // continua aberto atrás.
        clipboardPopup.visualParent = root.anchorOr(anchor);
        clipboardPopup.visible = true;
        menu.visible = false;
        clipboardPopup.requestActivate();
        clipboardView.focusSearch();
    }

    // Ações dos itens do Matiz no menu do botão direito.
    function builtinRows(key) {
        const row = function (id, label) {
            return { id: id, label: label, enabled: true, separator: false, toggle: "", checked: false, submenu: false };
        };
        if (key === Tray.CLIPBOARD) {
            return [row(1, S.t("Abrir o histórico")), row(2, S.t("Limpar o histórico")),
                    row(3, S.t("Configurar a área de transferência…"))];
        }
        return [row(1, S.t("Abrir o KDE Connect")), row(3, S.t("Configurar o KDE Connect…"))];
    }
    function builtinAction(key, id, anchor) {
        if (key === Tray.CLIPBOARD) {
            if (id === 1) {
                root.openClipboard(anchor);
            } else if (id === 2) {
                clipboardHistory.clearHistory();
            } else {
                root.closePopups();
                klipper.configure();
            }
        } else {
            root.run(id === 1 ? "kstart -- kdeconnect-app" : Settings.command("kcm_kdeconnect"));
        }
    }

    function openMenu(entry, anchor) {
        root.pending = null;
        clipboardPopup.visible = false;
        // Clicar de novo no ícone do menu aberto fecha o menu.
        if (menu.visible && root.menuSource === entry.source && root.menuKey === entry.key) {
            menu.visible = false;
            return;
        }
        if (root.justClosed(menu) && menu.closedSource === entry.source && menu.closedKey === entry.key) {
            return;
        }
        if (entry.builtin) {
            root.showMenu(entry, "", anchor, [{ id: 0, title: "", rows: root.builtinRows(entry.key), loaded: true }]);
            return;
        }
        client.menuPath(entry.source, function (path) {
            if (path.length === 0) {
                const at = root.point(anchor);
                client.contextMenu(entry.source, at.x, at.y);
                return;
            }
            root.showMenu(entry, path, anchor, [{ id: 0, title: "", rows: [], loaded: false }]);
            root.loadLevel(0);
        });
    }
    function showMenu(entry, path, anchor, stack) {
        root.menuKey = entry.key;
        root.menuSource = entry.source;
        root.menuPath = path;
        root.menuStack = stack;
        menu.anchorItem = root.anchorOr(anchor);
        menu.visualParent = root.anchorOr(anchor);
        menu.visible = true;
        menu.requestActivate();
    }
    function loadLevel(id) {
        const source = root.menuSource;
        client.menu(source, root.menuPath, id, function (rows) {
            const stack = root.menuStack.slice();
            const top = stack[stack.length - 1];
            if (source !== root.menuSource || !top || top.id !== id) {
                return;
            }
            stack[stack.length - 1] = { id: id, title: top.title, rows: rows, loaded: true };
            root.menuStack = stack;
        });
    }
    function closeMenu() {
        menu.visible = false;
    }

    fullRepresentation: AppIconsView {
        entries: root.barEntries
        hiddenCount: root.trayEntries.length
        hiddenAttention: root.trayAttention
        overflowOpen: overflow.visible
        incoming: overflowView.carried
        openKey: menu.visible ? root.menuKey : clipboardPopup.visible ? Tray.CLIPBOARD : ""
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        onPressed: function (entry, button, anchor) {
            root.press(entry, button, anchor);
        }
        onScrolled: function (entry, delta) {
            if (!entry.builtin) {
                client.scroll(entry.source, delta);
            }
        }
        onChevronClicked: {
            if (overflow.visible) {
                overflow.visible = false;
            } else if (!root.justClosed(overflow)) {
                root.openOverflow();
            }
        }
        onChevronHovered: {
            if (!overflow.visible && !hoverOpen.running) {
                hoverOpen.start();
            }
        }
        // Saiu da seta (ou o arrasto acabou) antes do tempo: o painel não abre sozinho depois.
        onChevronLeft: hoverOpen.stop()
        onDropped: function (key, where, index) {
            hoverOpen.stop();
            root.queue(key, where, index);
        }
    }

    // O painel da seta. Fica aberto enquanto um menu ou a área de transferência aberta dele estiver
    // na frente, e fecha junto com eles.
    // Um menu ou o histórico aberto a partir do painel da seta fechou: o painel fica se a pessoa
    // clicou nele (ele é a janela ativa) e fecha se o clique foi fora. A ativação chega um instante
    // depois do fechamento, daí a espera.
    Timer {
        id: overflowCheck
        interval: 150
        onTriggered: {
            if (overflow.visible && !overflow.active && !menu.visible && !clipboardPopup.visible) {
                overflow.visible = false;
            }
        }
    }

    PlasmaCore.Dialog {
        id: overflow

        property double hiddenAt: 0

        type: PlasmaCore.Dialog.PopupMenu
        location: Plasmoid.location
        hideOnWindowDeactivate: !menu.visible && !clipboardPopup.visible
        flags: Qt.WindowStaysOnTopHint
        onVisibleChanged: {
            if (!visible) {
                hiddenAt = Date.now();
            }
        }

        mainItem: OverflowView {
            id: overflowView
            // O painel segue o conteúdo quando um item entra ou sai com ele aberto: o Dialog só
            // acompanha o tamanho de fato do item, não o implícito.
            width: implicitWidth
            height: implicitHeight
            entries: root.trayEntries
            openKey: menu.visible ? root.menuKey : clipboardPopup.visible ? Tray.CLIPBOARD : ""
            focus: true
            Keys.onEscapePressed: overflow.visible = false
            onPressed: function (entry, button, anchor) {
                root.press(entry, button, anchor);
            }
            onScrolled: function (entry, delta) {
                if (!entry.builtin) {
                    client.scroll(entry.source, delta);
                }
            }
            onDropped: function (key, index) {
                root.queue(key, "tray", index);
            }
        }
    }

    PlasmaCore.Dialog {
        id: clipboardPopup

        property double hiddenAt: 0

        type: PlasmaCore.Dialog.PopupMenu
        location: Plasmoid.location
        hideOnWindowDeactivate: true
        flags: Qt.WindowStaysOnTopHint
        onVisibleChanged: {
            if (!visible) {
                hiddenAt = Date.now();
                overflowCheck.restart();
            }
        }

        mainItem: ClipboardView {
            id: clipboardView
            width: 360
            height: 440
            history: clipboardHistory
            Keys.onEscapePressed: clipboardPopup.visible = false
            onChosen: function (uuid) {
                clipboardHistory.moveToTop(uuid);
                root.closePopups();
            }
            onRemoved: function (uuid) {
                clipboardHistory.remove(uuid);
            }
            onClearRequested: clipboardHistory.clearHistory()
            onConfigureRequested: {
                root.closePopups();
                klipper.configure();
            }
        }
    }

    PlasmaCore.Dialog {
        id: menu

        // Ícone que abriu o menu: ações que abrem outro popup (o histórico) partem dele.
        property Item anchorItem: null
        property double hiddenAt: 0
        // De quem era o menu que acabou de fechar (veja root.justClosed).
        property string closedKey: ""
        property string closedSource: ""

        type: PlasmaCore.Dialog.PopupMenu
        location: Plasmoid.location
        hideOnWindowDeactivate: true
        flags: Qt.WindowStaysOnTopHint
        onVisibleChanged: {
            if (!visible) {
                hiddenAt = Date.now();
                closedKey = root.menuKey;
                closedSource = root.menuSource;
                root.menuKey = "";
                root.menuSource = "";
                root.menuStack = [];
                overflowCheck.restart();
            }
        }

        mainItem: MenuView {
            readonly property var level: root.menuStack.length > 0 ? root.menuStack[root.menuStack.length - 1] : null
            width: 280
            rows: level ? level.rows : []
            title: level ? level.title : ""
            nested: root.menuStack.length > 1
            loading: level !== null && !level.loaded
            focus: true
            Keys.onEscapePressed: root.closeMenu()
            onTriggered: function (id) {
                const key = root.menuKey;
                // O menu de um item do Matiz é montado aqui, sem caminho de dbusmenu.
                const builtin = root.menuPath.length === 0;
                const anchor = menu.anchorItem;
                if (builtin) {
                    // O histórico abre no lugar do menu, partindo do mesmo ícone.
                    if (key === Tray.CLIPBOARD && id === 1) {
                        root.openClipboard(anchor);
                        return;
                    }
                    root.closeMenu();
                    root.builtinAction(key, id, anchor);
                    return;
                }
                client.trigger(root.menuSource, root.menuPath, id);
                root.closePopups();
            }
            onSubmenuRequested: function (id, label) {
                root.menuStack = root.menuStack.concat([{ id: id, title: label, rows: [], loaded: false }]);
                root.loadLevel(id);
            }
            onBack: root.menuStack = root.menuStack.slice(0, -1)
        }
    }
}
