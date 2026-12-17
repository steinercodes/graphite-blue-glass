"""Um app falso na bandeja (StatusNotifierItem com dbusmenu), para testar o widget de ícones de apps.

Roda num D-Bus de sessão isolado (tests/test_appicons_dbus.py), nunca no da sessão de verdade.
Escreve "READY" quando o nome está registrado e uma linha JSON por chamada recebida, com a
assinatura D-Bus dos argumentos: é ela que diz se o widget manda os tipos que a especificação pede.
"""

from __future__ import annotations

import json
import sys
from typing import Any

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

SERVICE = "org.kde.StatusNotifierItem-4242-1"

XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
    <property name="Menu" type="o" access="read"/>
  </interface>
  <interface name="com.canonical.dbusmenu">
    <method name="GetLayout">
      <arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
      <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="Event">
      <arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/>
      <arg type="u" direction="in"/>
    </method>
    <method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
  </interface>
  <interface name="org.graphiteblue.Test">
    <method name="Echo"><arg type="v" direction="in"/></method>
  </interface>
</node>
"""

# Menu: rótulos com atalho (_), um item desligado, um marcado, um oculto, um submenu e HTML no texto.
MENU: dict[str, Any] = {
    "id": 0,
    "props": {"children-display": GLib.Variant("s", "submenu")},
    "children": [
        {"id": 1, "props": {"label": GLib.Variant("s", "_Abrir")}},
        {"id": 2, "props": {"type": GLib.Variant("s", "separator")}},
        {"id": 3, "props": {"label": GLib.Variant("s", "Desligado"), "enabled": GLib.Variant("b", False)}},
        {
            "id": 4,
            "props": {
                "label": GLib.Variant("s", "Modo __escuro"),
                "toggle-type": GLib.Variant("s", "checkmark"),
                "toggle-state": GLib.Variant("i", 1),
            },
        },
        {"id": 5, "props": {"label": GLib.Variant("s", "Oculto"), "visible": GLib.Variant("b", False)}},
        {
            "id": 6,
            "props": {"label": GLib.Variant("s", "<b>Mais</b>"), "children-display": GLib.Variant("s", "submenu")},
            "children": [{"id": 7, "props": {"label": GLib.Variant("s", "Sub _item")}}],
        },
    ],
}


def find(node: dict[str, Any], wanted: int) -> dict[str, Any] | None:
    if node["id"] == wanted:
        return node
    for child in node.get("children", []):
        if (found := find(child, wanted)) is not None:
            return found
    return None


def layout(node: dict[str, Any], depth: int) -> tuple[int, dict[str, GLib.Variant], list[GLib.Variant]]:
    """O nó e os filhos até `depth` níveis abaixo (-1: todos), como o GetLayout da especificação."""
    if depth == 0:
        return node["id"], node["props"], []
    children = [GLib.Variant("(ia{sv}av)", layout(child, depth - 1)) for child in node.get("children", [])]
    return node["id"], node["props"], children


def log(entry: dict[str, Any]) -> None:
    print(json.dumps(entry), flush=True)


def on_call(
    _connection: Gio.DBusConnection,
    _sender: str,
    path: str,
    _interface: str,
    method: str,
    parameters: GLib.Variant,
    invocation: Gio.DBusMethodInvocation,
) -> None:
    entry = {"path": path, "method": method, "signature": parameters.get_type_string(), "args": parameters.unpack()}
    # O tipo dentro de cada variant: o módulo D-Bus do Plasma decide como embrulhar o valor.
    entry["inner"] = [
        parameters.get_child_value(i).get_variant().get_type_string()
        for i in range(parameters.n_children())
        if parameters.get_child_value(i).get_type_string() == "v"
    ]
    log(entry)
    if method == "GetLayout":
        node = find(MENU, parameters.unpack()[0])
        if node is None:
            invocation.return_dbus_error("com.canonical.dbusmenu.Error", "id desconhecido")
            return
        invocation.return_value(GLib.Variant("(u(ia{sv}av))", (7, layout(node, parameters.unpack()[1]))))
    elif method == "AboutToShow":
        invocation.return_value(GLib.Variant("(b)", (False,)))
    else:
        invocation.return_value(None)


def on_property(
    _connection: Gio.DBusConnection, _sender: str, path: str, _interface: str, name: str
) -> GLib.Variant | None:
    log({"path": path, "property": name})
    # /StatusNotifierItem tem menu; /NoMenu responde "/" (sem menu), como a especificação permite, e
    # /QtNoMenu responde "/NO_DBUSMENU", como o Qt (QSystemTrayIcon) e o KStatusNotifierItem sem menu.
    menus = {"/StatusNotifierItem": "/MenuBar", "/NoMenu": "/", "/QtNoMenu": "/NO_DBUSMENU"}
    return GLib.Variant("o", menus[path])


def main() -> int:
    connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    info = Gio.DBusNodeInfo.new_for_xml(XML)
    for path in ("/StatusNotifierItem", "/NoMenu", "/QtNoMenu"):
        connection.register_object(path, info.interfaces[0], on_call, on_property, None)
    connection.register_object("/MenuBar", info.interfaces[1], on_call, None, None)
    connection.register_object("/Test", info.interfaces[2], on_call, None, None)
    reply = connection.call_sync(
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus",
        "RequestName",
        GLib.Variant("(su)", (SERVICE, 4)),
        GLib.VariantType("(u)"),
        Gio.DBusCallFlags.NONE,
        -1,
        None,
    )
    if reply.unpack()[0] != 1:
        print(f"nome {SERVICE} não ficou com o app falso", file=sys.stderr, flush=True)
        return 1
    print("READY", flush=True)
    loop = GLib.MainLoop()
    GLib.timeout_add_seconds(60, loop.quit)
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
