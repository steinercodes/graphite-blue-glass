import QtQuick
import org.kde.plasma.workspace.dbus as DBus
import "Tray.js" as Tray

// Conversa com os apps pelo D-Bus da sessão: cliques (org.kde.StatusNotifierItem) e menu
// (com.canonical.dbusmenu). Tudo assíncrono; um app que não responde não trava a barra.
QtObject {
    id: client

    // Um pedido que falhou (app fechado, método que o app não tem): para a ação de reserva.
    signal failed(string member, string source)

    // `fail`, quando dado, recebe a falha no lugar do sinal `failed`.
    function call(source, iface, member, args, done, fail) {
        const target = Tray.splitSource(source);
        if (target.service.length === 0) {
            return;
        }
        DBus.SessionBus.asyncCall({ service: target.service, path: target.path, iface: iface, member: member,
                                    arguments: args },
                                  function (reply) {
                                      if (done) {
                                          done(reply);
                                      }
                                  },
                                  function () {
                                      if (fail) {
                                          fail();
                                      } else {
                                          client.failed(member, source);
                                      }
                                  });
    }
    function item(source, member, args) {
        client.call(source, "org.kde.StatusNotifierItem", member, args, null);
    }

    function activate(source, x, y) {
        client.item(source, "Activate", [new DBus.int32(x), new DBus.int32(y)]);
    }
    function secondaryActivate(source, x, y) {
        client.item(source, "SecondaryActivate", [new DBus.int32(x), new DBus.int32(y)]);
    }
    function contextMenu(source, x, y) {
        client.item(source, "ContextMenu", [new DBus.int32(x), new DBus.int32(y)]);
    }
    function scroll(source, delta) {
        client.item(source, "Scroll", [new DBus.int32(delta), new DBus.string("vertical")]);
    }

    // O caminho do menu do app; vazio quando ele não exporta um (aí vale o ContextMenu dele): sem
    // a propriedade, com "/" ou com "/NO_DBUSMENU", o caminho que o Qt (QSystemTrayIcon) e o KDE
    // (KStatusNotifierItem) usam para "sem menu".
    function menuPath(source, done) {
        client.call(source, "org.freedesktop.DBus.Properties", "Get",
                    [new DBus.string("org.kde.StatusNotifierItem"), new DBus.string("Menu")],
                    function (reply) {
                        done(Tray.menuPathOf(Tray.unwrap(reply.value)));
                    },
                    function () {
                        done("");
                    });
    }
    // As linhas de um nível do menu (0 é a raiz), só esse nível (profundidade 1, como a
    // libdbusmenu-qt): os submenus vêm quando abertos. Avisa antes, como o Plasma, para o app montar
    // um menu que ele só preenche na hora; o aviso é opcional na especificação, então a falha dele
    // não impede a leitura. Uma leitura que falha dá um nível vazio ("Menu vazio"), nunca uma
    // espera sem fim.
    function menu(source, path, id, done) {
        const service = Tray.splitSource(source).service;
        const menuSource = service + path;
        const read = function () {
            client.call(menuSource, "com.canonical.dbusmenu", "GetLayout",
                        [new DBus.int32(id), new DBus.int32(1), []],
                        function (reply) {
                            const values = Tray.list(reply.values) || [];
                            done(Tray.menuRows(values.length > 1 ? values[1] : null));
                        },
                        function () {
                            done([]);
                        });
        };
        client.call(menuSource, "com.canonical.dbusmenu", "AboutToShow", [new DBus.int32(id)], read, read);
    }
    // O variant leva o número do JavaScript (vira "i"); um DBus.int32 dentro dele não chega ao app.
    function trigger(source, path, id) {
        const menuSource = Tray.splitSource(source).service + path;
        client.call(menuSource, "com.canonical.dbusmenu", "Event",
                    [new DBus.int32(id), new DBus.string("clicked"), new DBus.variant(0),
                     new DBus.uint32(Math.floor(Date.now() / 1000) % 4294967296)],
                    null);
    }
}
