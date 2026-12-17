"""O widget de ícones de apps conversa com um app falso num D-Bus isolado.

Sobe um `dbus-daemon` próprio, sem ativação de serviços (nada de fora começa a rodar nele), o app
falso de tests/fake_status_item.py e o cliente D-Bus do widget no `qml6`. Confere o que o app
recebeu (método e assinatura) e o que o widget entendeu do menu. Nada toca a sessão de verdade.
"""

from __future__ import annotations

import json
import os
import select
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.test_plasmoids import QML, write_plasmoids

DBUS_DAEMON = shutil.which("dbus-daemon")
FAKE = Path(__file__).with_name("fake_status_item.py")

pytestmark = pytest.mark.skipif(QML is None or DBUS_DAEMON is None, reason="qml6 ou dbus-daemon não encontrado")

BUS_CONFIG = """<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig>
  <type>session</type>
  <listen>unix:dir=__DIR__</listen>
  <auth>EXTERNAL</auth>
  <policy context="default">
    <allow send_destination="*" eavesdrop="true"/>
    <allow eavesdrop="true"/>
    <allow own="*"/>
  </policy>
</busconfig>
"""

HARNESS = r"""
import QtQuick
import QtQuick.Window
import org.kde.plasma.workspace.dbus as DBus
import "__ROOT__/org.graphiteblue.appicons/contents/ui" as Apps

Window {
    width: 400; height: 600; visible: true
    property var r: ({ failed: [] })
    readonly property string source: "org.kde.StatusNotifierItem-4242-1/StatusNotifierItem"
    Apps.TrayClient {
        id: client
        onFailed: function (member, source) { r.failed.push([member, source]); }
    }
    Apps.MenuView { id: view; width: 280 }
    function find(item, name) {
        if (item.objectName === name) return item;
        const kids = item.children || [];
        for (let i = 0; i < kids.length; i++) { const f = find(kids[i], name); if (f) return f; }
        if (item.contentItem) { const f = find(item.contentItem, name); if (f) return f; }
        return null;
    }
    Component.onCompleted: {
        client.menuPath(source, function (path) {
            r.path = path;
            client.menu(source, path, 0, function (rows) {
                r.rows = rows;
                view.rows = rows;
                client.menu(source, path, 6, function (sub) { r.sub = sub; });
                client.trigger(source, path, 1);
            });
        });
        client.menuPath("org.kde.StatusNotifierItem-4242-1/NoMenu", function (path) { r.noMenu = path; });
        client.menuPath("org.kde.StatusNotifierItem-4242-1/QtNoMenu", function (path) { r.qtNoMenu = path; });
        // App que sumiu: sem caminho de menu e com um menu vazio, nunca uma espera sem fim.
        client.menuPath("org.kde.StatusNotifierItem-1-1/StatusNotifierItem", function (path) { r.deadPath = path; });
        client.menu("org.kde.StatusNotifierItem-1-1/StatusNotifierItem", "/MenuBar", 0,
                    function (rows) { r.deadMenu = rows; });
        client.activate(source, 10, 20);
        client.secondaryActivate(source, 11, 21);
        client.contextMenu(source, 12, 22);
        client.scroll(source, -240);
        client.activate("org.kde.StatusNotifierItem-1-1/StatusNotifierItem", 0, 0);
        // A forma de variant que os widgets usam (perfil de energia na Central de controle).
        DBus.SessionBus.asyncCall({ service: "org.kde.StatusNotifierItem-4242-1", path: "/Test",
                                    iface: "org.graphiteblue.Test", member: "Echo",
                                    arguments: [new DBus.variant(String("balanced"))] },
                                  function () { r.echo = "ok"; },
                                  function (reply) { r.echo = reply.error ? reply.error.message : "erro"; });
    }
    Timer {
        interval: 2500; running: true
        onTriggered: {
            r.labels = [];
            for (let i = 0; i < (r.rows || []).length; i++) {
                const row = find(view, "row" + i);
                const label = row ? find(row, "label") : null;
                r.labels.push(label ? [label.text, label.textFormat === Text.PlainText] : null);
            }
            console.log("RESULT " + JSON.stringify(r));
            Qt.quit();
        }
    }
}
"""


def wait_line(process: subprocess.Popen[str], timeout: float) -> str:
    """Primeira linha da saída do processo, sem travar o teste se ela não vier."""
    assert process.stdout is not None
    ready, _, _ = select.select([process.stdout], [], [], timeout)
    assert ready, "o processo não respondeu a tempo"
    return process.stdout.readline().strip()


def stop(process: subprocess.Popen[str]) -> str:
    process.terminate()
    try:
        output, _ = process.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        output, _ = process.communicate()
    return output or ""


def test_app_icons_talk_to_an_app_with_the_types_of_the_specification(
    token_data: dict[str, Any], tmp_path: Path
) -> None:
    assert QML is not None and DBUS_DAEMON is not None
    bus = tmp_path / "bus"
    bus.mkdir()
    config = tmp_path / "bus.conf"
    config.write_text(BUS_CONFIG.replace("__DIR__", str(bus)), encoding="utf-8")
    daemon = subprocess.Popen(
        [DBUS_DAEMON, f"--config-file={config}", "--nofork", "--print-address=1"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    fake: subprocess.Popen[str] | None = None
    try:
        address = wait_line(daemon, 10)
        assert address.startswith("unix:"), address
        home = tmp_path / "home"
        env = {
            **os.environ,
            "DBUS_SESSION_BUS_ADDRESS": address,
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local/share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "QT_FORCE_STDERR_LOGGING": "1",
            "QT_QPA_PLATFORM": "offscreen",
        }
        fake = subprocess.Popen(
            [sys.executable, "-I", str(FAKE)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=env,
        )
        assert wait_line(fake, 15) == "READY"
        root = write_plasmoids(token_data, tmp_path / "plasmoids")
        harness = tmp_path / "appicons.qml"
        harness.write_text(HARNESS.replace("__ROOT__", root.as_uri()), encoding="utf-8")
        done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
        output = done.stdout + done.stderr
        lines = [line for line in output.splitlines() if "RESULT " in line]
        assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
        assert "org.graphiteblue" not in output, output
        result = json.loads(lines[-1].split("RESULT ", 1)[1])
    finally:
        calls_text = stop(fake) if fake is not None else ""
        stop(daemon)
    calls = [json.loads(line) for line in calls_text.splitlines() if line.startswith("{")]
    methods = [(c.get("path"), c.get("method") or c.get("property"), c.get("signature")) for c in calls]

    # O widget entendeu o menu: rótulos sem o "_" do atalho, o oculto fora, desligado e marcado.
    assert result["path"] == "/MenuBar" and result["noMenu"] == "" and result["qtNoMenu"] == ""
    assert result["deadPath"] == "" and result["deadMenu"] == []
    rows = [
        (row["id"], row["label"], row["enabled"], row["separator"], row["checked"], row["submenu"])
        for row in result["rows"]
    ]
    assert rows == [
        (1, "Abrir", True, False, False, False),
        (2, "", True, True, False, False),
        (3, "Desligado", False, False, False, False),
        (4, "Modo _escuro", True, False, True, False),
        (6, "<b>Mais</b>", True, False, False, True),
    ]
    assert [row["label"] for row in result["sub"]] == ["Sub item"]
    # O HTML do app sai como texto puro na tela.
    assert result["labels"][4] == ["<b>Mais</b>", True]
    # Um app que sumiu: o pedido falha e o widget sabe (para abrir o menu no lugar).
    assert result["failed"] == [["Activate", "org.kde.StatusNotifierItem-1-1/StatusNotifierItem"]]

    # O app recebeu cada pedido com a assinatura da especificação.
    assert ("/StatusNotifierItem", "Activate", "(ii)") in methods
    assert ("/StatusNotifierItem", "SecondaryActivate", "(ii)") in methods
    assert ("/StatusNotifierItem", "ContextMenu", "(ii)") in methods
    assert ("/StatusNotifierItem", "Scroll", "(is)") in methods
    assert ("/MenuBar", "Event", "(isvu)") in methods
    by_method = {c.get("method"): c for c in calls if c.get("method")}
    assert by_method["Activate"]["args"] == [10, 20]
    assert by_method["Scroll"]["args"] == [-240, "vertical"]
    assert by_method["Event"]["args"][:3] == [1, "clicked", 0]
    assert by_method["Event"]["inner"] == ["i"]
    assert result["echo"] == "ok" and by_method["Echo"]["inner"] == ["s"]
    # Antes de ler um nível do menu, o widget avisa o app (para menus montados na hora).
    menu_calls = [(c["method"], c["args"][0]) for c in calls if c.get("path") == "/MenuBar" and c.get("method")]
    assert menu_calls.index(("AboutToShow", 0)) < menu_calls.index(("GetLayout", 0))
    assert menu_calls.index(("AboutToShow", 6)) < menu_calls.index(("GetLayout", 6))


def test_no_widget_wraps_a_dbus_type_in_a_variant() -> None:
    # `new DBus.variant(new DBus.string(...))` não sai do processo: o Qt não sabe empacotar o tipo do
    # módulo dentro de um variant ("Unregistered type Plasma::DBus::STRING", Plasma 6.8.4). O valor
    # vai cru (texto ou número do JavaScript), como no teste acima.
    sources = Path(__file__).parents[1] / "src/plasma/plasmoids"
    offenders = [
        str(path.relative_to(sources))
        for path in sorted(sources.rglob("*.qml"))
        if "DBus.variant(new DBus." in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
