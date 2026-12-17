"""Executa o script de layout gerado contra uma API do Plasma simulada.

O script roda no motor JavaScript do Qt (`qml6 -platform offscreen`), o mesmo
motor do plasmashell, sem tocar a sessão. A simulação cobre só a parte da API de
scripts do Plasma 6 que o script usa; o comportamento real dos painéis é
verificado no desktop (docs/compatibility.md).
"""

from __future__ import annotations

import itertools
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from matiz import build, i18n
from matiz.tokens import parse_tokens
from matiz_install.installer import dock_script
from tests.conftest import SRC_DIR

LAYOUT = "plasma/look-and-feel/Obsidiana{mode}/contents/layouts/org.kde.plasma.desktop-layout.js"
QML = next((path for path in (shutil.which("qml6"), "/usr/lib/qt6/bin/qml") if path and Path(path).exists()), None)

pytestmark = pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado: o script não pode ser executado")

# API simulada. `existing` descreve painéis e widgets já presentes antes do script.
HARNESS = r"""
import QtQuick
QtObject {
    Component.onCompleted: {
        var setup = __SETUP__;
        var prints = [];
        var panelsList = [];
        function Widget(type) {
            this.type = type; this.config = {}; this.currentConfigGroup = []; this.globalShortcut = "";
            this.removed = false; this.geometry = null;
        }
        Widget.prototype.writeConfig = function (key, value) {
            this.config[this.currentConfigGroup.concat([key]).join("/")] = value;
        };
        Widget.prototype.readConfig = function (key, fallback) {
            var path = this.currentConfigGroup.concat([key]).join("/");
            return path in this.config ? this.config[path] : fallback;
        };
        Widget.prototype.reloadConfig = function () { this.reloaded = true; };
        Widget.prototype.remove = function () { this.removed = true; };
        function Panel() {
            this.location = "floating"; this.height = 0; this.floating = false; this.lengthMode = "fill";
            this.alignment = "left"; this.hiding = "normal"; this.items = []; this.removed = false;
            this.screen = 0; // o Plasma põe o painel novo na primeira tela
            panelsList.push(this);
        }
        Panel.prototype.addWidget = function (type) {
            var w = new Widget(type);
            // Uma bandeja nova vem com os itens padrão do Plasma já gravados (como uma lista).
            if (type === "org.kde.plasma.systemtray") {
                w.config["General/extraItems"] = setup.trayDefaults.slice();
                w.config["General/knownItems"] = setup.trayDefaults.slice();
            }
            this.items.push(w);
            return w;
        };
        Panel.prototype.remove = function () { this.removed = true; };
        Panel.prototype.widgets = function (type) {
            return this.items.filter(function (w) { return !w.removed && (!type || w.type === type); });
        };
        function Desktop(screen, types) {
            this.screen = screen; this.items = types.map(function (t) { return new Widget(t); });
        }
        // Como no Plasma, um widget tirado não aparece mais.
        Desktop.prototype.widgets = function () { return this.items.filter(function (w) { return !w.removed; }); };
        Desktop.prototype.addWidget = function (type, x, y, w, h) {
            var widget = new Widget(type); widget.geometry = [x, y, w, h]; this.items.push(widget); return widget;
        };
        // Um painel é a lista de widgets (primeira tela) ou {screen, widgets}.
        setup.panels.forEach(function (entry) {
            var p = new Panel();
            var types = Array.isArray(entry) ? entry : entry.widgets;
            p.screen = Array.isArray(entry) ? 0 : entry.screen;
            // Um widget é o tipo ou {type, config}, com a configuração gravada antes do script.
            types.forEach(function (t) {
                var w = p.addWidget(typeof t === "string" ? t : t.type);
                if (typeof t !== "string") {
                    Object.keys(t.config).forEach(function (key) { w.config[key] = t.config[key]; });
                }
            });
        });
        var desktopsList = setup.desktops.map(function (d) {
            var desktop = new Desktop(d.screen, d.widgets);
            desktop.otherActivity = d.otherActivity === true;
            return desktop;
        });
        var api = {
            Panel: Panel,
            panels: function () { return panelsList.filter(function (p) { return !p.removed; }); },
            desktopsForActivity: function (id) {
                return id === "atividade" ? desktopsList.filter(function (d) { return !d.otherActivity; }) : [];
            },
            desktops: function () { return desktopsList; },
            currentActivity: function () { return "atividade"; },
            screenGeometry: function (screen) { return { x: 0, y: 0, width: 2560, height: 1080 }; },
            applicationExists: function (name) { return setup.installed.indexOf(name) !== -1; },
            knownWidgetTypes: setup.widgetTypes,
            print: function (text) { prints.push(String(text)); },
            locale: setup.locale,
            locked: setup.locked
        };
        var names = Object.keys(api);
        var run = Function.apply(null, names.concat([__SCRIPT__]));
        var error = null;
        try {
            run.apply(null, names.map(function (n) { return api[n]; }));
        } catch (e) {
            error = String(e);
        }
        function widgetData(w) {
            return {
                type: w.type, config: w.config, shortcut: w.globalShortcut,
                removed: w.removed, geometry: w.geometry, reloaded: w.reloaded === true
            };
        }
        var result = {
            error: error,
            prints: prints,
            panels: panelsList.map(function (p) {
                return {
                    location: p.location, height: p.height, floating: p.floating, lengthMode: p.lengthMode,
                    alignment: p.alignment, hiding: p.hiding, removed: p.removed, screen: p.screen,
                    widgets: p.items.map(widgetData)
                };
            }),
            desktops: desktopsList.map(function (d) { return { screen: d.screen, widgets: d.items.map(widgetData) }; })
        };
        console.log("RESULT " + JSON.stringify(result));
        Qt.quit();
    }
}
"""

DEFAULT_SETUP: dict[str, Any] = {
    "panels": [["org.kde.plasma.kickoff", "org.kde.plasma.icontasks"]],
    "desktops": [
        {"screen": 0, "widgets": ["org.kde.plasma.notes", "org.kde.plasma.digitalclock"]},
        {"screen": 1, "widgets": ["org.kde.plasma.digitalclock"]},
    ],
    "installed": ["org.kde.konsole.desktop", "systemsettings.desktop"],
    "widgetTypes": [
        "org.kde.plasma.kickoff",
        *(
            f"org.graphiteblue.{name}"
            for name in (
                "launcher",
                "places",
                "session",
                "power",
                "workspaces",
                "topclock",
                "clock",
                "player",
                "system",
                "network",
                "weather",
                "dock",
                "connection",
                "sound",
                "controlcenter",
                "appicons",
                "notifications",
            )
        ),
    ],
    "locked": False,
    # Itens que uma bandeja nova grava sozinha no Plasma 6.8.4 (os da barra de referência).
    "trayDefaults": [
        "org.kde.plasma.clipboard",
        "org.kde.plasma.notifications",
        "org.kde.plasma.networkmanagement",
        "org.kde.plasma.volume",
        "org.kde.plasma.brightness",
        "org.kde.plasma.battery",
    ],
    # A API de scripts do Plasma 6.8.4 dá o idioma em `locale` (QLocale::system().name()).
    "locale": "pt_BR",
}


def layout_script(token_data: dict[str, Any], mode: str = "Glass", **layout: dict[str, Any]) -> str:
    for section, values in layout.items():
        token_data["layout"][section].update(values)
    plan = build.plan(parse_tokens(token_data), SRC_DIR)
    return plan.files[f"{mode.lower()}/{LAYOUT.format(mode=mode)}"].decode("utf-8")


def run(script: str, tmp_path: Path, setup: dict[str, Any] | None = None) -> dict[str, Any]:
    assert QML is not None
    harness = HARNESS.replace("__SETUP__", json.dumps(setup or DEFAULT_SETUP)).replace("__SCRIPT__", json.dumps(script))
    qml = tmp_path / "harness.qml"
    qml.write_text(harness, encoding="utf-8")
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen"}
    done = subprocess.run([QML, str(qml)], capture_output=True, text=True, timeout=60, env=env, check=False)
    lines = [line for line in (done.stdout + done.stderr).splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{done.stdout}\n{done.stderr}"
    result: dict[str, Any] = json.loads(lines[-1].split("RESULT ", 1)[1])
    assert result["error"] is None, result["error"]
    return result


def live_panels(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [panel for panel in result["panels"] if not panel["removed"]]


def types(widgets: list[dict[str, Any]]) -> list[str]:
    return [widget["type"] for widget in widgets if not widget["removed"]]


def test_replaces_panels_with_topbar_and_dock(token_data: dict[str, Any], tmp_path: Path) -> None:
    result = run(layout_script(token_data), tmp_path)
    assert result["prints"] == ["graphite-blue: layout aplicado"]
    assert [panel["removed"] for panel in result["panels"][:1]] == [True]
    topbar, dock = live_panels(result)
    assert (topbar["location"], topbar["height"], topbar["floating"]) == ("top", 36, False)
    assert types(topbar["widgets"]) == [
        "org.graphiteblue.launcher",
        "org.graphiteblue.places",
        "org.graphiteblue.session",
        "org.kde.plasma.panelspacer",
        "org.graphiteblue.workspaces",
        "org.kde.plasma.panelspacer",
        "org.graphiteblue.appicons",
        "org.graphiteblue.controlcenter",
        "org.graphiteblue.topclock",
        "org.graphiteblue.notifications",
        "org.graphiteblue.power",
    ]
    launcher = topbar["widgets"][0]
    assert launcher["shortcut"] == "Alt+F1"
    assert launcher["config"] == {"General/icon": "graphite-blue", "General/menuLabel": "Aplicativos"}
    padding = token_data["geometry"]["frame_padding"]
    assert dock["location"] == "bottom"
    assert dock["height"] == 48 + 2 * padding
    assert (dock["floating"], dock["lengthMode"], dock["alignment"], dock["hiding"]) == (
        True,
        "fit",
        "center",
        "dodgewindows",
    )
    assert types(dock["widgets"]) == ["org.graphiteblue.dock"]


def test_the_matiz_tray_and_bell_take_over_from_the_plasma_tray(token_data: dict[str, Any], tmp_path: Path) -> None:
    """Sem a bandeja do Plasma, os avisos de notificação são os do sino do Matiz (ADR 0011)."""
    result = run(layout_script(token_data), tmp_path)
    topbar = live_panels(result)[0]
    assert all(w["type"] != "org.kde.plasma.systemtray" for w in topbar["widgets"])
    clock = next(w for w in topbar["widgets"] if w["type"] == "org.graphiteblue.topclock")
    bell = next(w for w in topbar["widgets"] if w["type"] == "org.graphiteblue.notifications")
    assert clock["config"] == {}
    assert bell["config"] == {"General/notificationPopups": True}


def test_the_bell_leaves_the_popups_to_a_plasma_tray_on_another_screen(
    token_data: dict[str, Any], tmp_path: Path
) -> None:
    """Uma bandeja do Plasma que fica (num painel de outra tela) mostra os avisos: o sino não os liga."""
    setup = {
        **DEFAULT_SETUP,
        "panels": [*DEFAULT_SETUP["panels"], {"screen": 1, "widgets": ["org.kde.plasma.systemtray"]}],
    }
    result = run(layout_script(token_data), tmp_path, setup)
    bell = next(w for p in live_panels(result) for w in p["widgets"] if w["type"] == "org.graphiteblue.notifications")
    assert bell["config"] == {}


def test_the_bell_leaves_the_popups_to_a_plasma_applet_on_the_desktop(
    token_data: dict[str, Any], tmp_path: Path
) -> None:
    desktops = [*DEFAULT_SETUP["desktops"], {"screen": 1, "widgets": ["org.kde.plasma.notifications"]}]
    result = run(layout_script(token_data), tmp_path, {**DEFAULT_SETUP, "desktops": desktops})
    bell = next(w for p in live_panels(result) for w in p["widgets"] if w["type"] == "org.graphiteblue.notifications")
    assert bell["config"] == {}


def topbar_bell(result: dict[str, Any]) -> dict[str, Any]:
    """O sino da barra nova (a de cima, criada pelo script)."""
    topbar = next(p for p in live_panels(result) if p["location"] == "top")
    return next(w for w in topbar["widgets"] if w["type"] == "org.graphiteblue.notifications")


def test_a_plasma_tray_without_notifications_leaves_the_popups_to_the_bell(
    token_data: dict[str, Any], tmp_path: Path
) -> None:
    """Uma bandeja que já conhece o applet de notificações e não o liga não mostra avisos."""
    tray = {
        "type": "org.kde.plasma.systemtray",
        "config": {
            "General/extraItems": ["org.kde.plasma.volume"],
            "General/knownItems": ["org.kde.plasma.notifications", "org.kde.plasma.volume"],
        },
    }
    setup = {**DEFAULT_SETUP, "panels": [*DEFAULT_SETUP["panels"], {"screen": 1, "widgets": [tray]}]}
    assert topbar_bell(run(layout_script(token_data), tmp_path, setup))["config"] == {
        "General/notificationPopups": True
    }


def test_another_bell_with_popups_keeps_them(token_data: dict[str, Any], tmp_path: Path) -> None:
    bell = {"type": "org.graphiteblue.notifications", "config": {"General/notificationPopups": "true"}}
    setup = {**DEFAULT_SETUP, "panels": [*DEFAULT_SETUP["panels"], {"screen": 1, "widgets": [bell]}]}
    assert topbar_bell(run(layout_script(token_data), tmp_path, setup))["config"] == {}


def test_counts_plasma_notifications_on_other_activities(token_data: dict[str, Any], tmp_path: Path) -> None:
    desktops = [
        *DEFAULT_SETUP["desktops"],
        {"screen": 0, "widgets": ["org.kde.plasma.notifications"], "otherActivity": True},
    ]
    result = run(layout_script(token_data), tmp_path, {**DEFAULT_SETUP, "desktops": desktops})
    assert topbar_bell(result)["config"] == {}


def test_only_the_topbar_launcher_answers_meta(token_data: dict[str, Any], tmp_path: Path) -> None:
    result = run(layout_script(token_data), tmp_path)
    shortcuts = {w["type"]: w["shortcut"] for panel in live_panels(result) for w in panel["widgets"] if w["shortcut"]}
    assert shortcuts == {"org.graphiteblue.launcher": "Alt+F1"}


def test_dock_skips_apps_that_are_not_installed(token_data: dict[str, Any], tmp_path: Path) -> None:
    result = run(layout_script(token_data), tmp_path)
    tasks = live_panels(result)[1]["widgets"][0]
    assert tasks["config"]["General/launchers"] == [
        "preferred://filemanager",
        "preferred://browser",
        "applications:org.kde.konsole.desktop",
        "applications:systemsettings.desktop",
    ]


def test_desktop_widgets_replace_only_their_own_kind_on_the_first_screen(
    token_data: dict[str, Any], tmp_path: Path
) -> None:
    result = run(layout_script(token_data), tmp_path)
    first, second = result["desktops"]
    assert types(first["widgets"]) == [
        "org.kde.plasma.notes",
        "org.graphiteblue.clock",
        "org.graphiteblue.player",
        "org.graphiteblue.system",
        "org.graphiteblue.network",
        "org.graphiteblue.weather",
    ]
    assert first["widgets"][1]["removed"] is True
    assert types(second["widgets"]) == ["org.kde.plasma.digitalclock"]
    for widget in first["widgets"][2:]:
        x, y, w, h = widget["geometry"]
        assert x >= 0 and x + w <= 2560 and y >= 0 and y + h <= 1080, widget


def test_running_twice_gives_the_same_layout(token_data: dict[str, Any], tmp_path: Path) -> None:
    script = layout_script(token_data)
    first = run(script, tmp_path)
    again = dict(DEFAULT_SETUP)
    again["panels"] = [types(panel["widgets"]) for panel in live_panels(first)]
    again["desktops"] = [{"screen": d["screen"], "widgets": types(d["widgets"])} for d in first["desktops"]]
    second = run(script, tmp_path, again)
    assert [types(p["widgets"]) for p in live_panels(second)] == [types(p["widgets"]) for p in live_panels(first)]
    assert [types(d["widgets"]) for d in second["desktops"]] == [types(d["widgets"]) for d in first["desktops"]]


def test_tokens_move_the_dock_and_turn_off_desktop_widgets(token_data: dict[str, Any], tmp_path: Path) -> None:
    script = layout_script(
        token_data,
        dock={"position": "left", "visibility": "autohide", "icon_size": 40},
        desktop={"widgets": False},
    )
    result = run(script, tmp_path)
    dock = live_panels(result)[1]
    assert (dock["location"], dock["hiding"]) == ("left", "autohide")
    assert dock["height"] == 40 + 2 * token_data["geometry"]["frame_padding"]
    assert types(result["desktops"][0]["widgets"]) == ["org.kde.plasma.notes"]


@pytest.mark.parametrize(
    "existing",
    [
        [
            "org.kde.plasma.systemmonitor",
            "org.kde.plasma.mediacontroller",
            "org.kde.plasma.systemmonitor.net",
            "org.kde.plasma.weather",
        ],
        ["org.graphiteblue.system", "org.graphiteblue.clock", "org.graphiteblue.player", "org.graphiteblue.network"],
    ],
)
def test_replaces_stock_and_own_desktop_widgets(
    token_data: dict[str, Any], tmp_path: Path, existing: list[str]
) -> None:
    setup = {**DEFAULT_SETUP, "desktops": [{"screen": 0, "widgets": ["org.kde.plasma.notes", *existing]}]}
    result = run(layout_script(token_data), tmp_path, setup)
    widgets = result["desktops"][0]["widgets"]
    assert all(widget["removed"] for widget in widgets[1 : 1 + len(existing)])
    assert types(widgets) == types(run(layout_script(token_data), tmp_path)["desktops"][0]["widgets"])


def test_missing_own_widgets_change_nothing(token_data: dict[str, Any], tmp_path: Path) -> None:
    known = [t for t in DEFAULT_SETUP["widgetTypes"] if t != "org.graphiteblue.player"]
    result = run(layout_script(token_data), tmp_path, {**DEFAULT_SETUP, "widgetTypes": known})
    assert result["prints"] == [
        "graphite-blue: erro: widgets do Matiz não instalados (org.graphiteblue.player); "
        "instale o componente global-theme"
    ]
    assert [panel["removed"] for panel in result["panels"]] == [False]
    assert all(not w["removed"] for d in result["desktops"] for w in d["widgets"])


def test_locked_shell_changes_nothing(token_data: dict[str, Any], tmp_path: Path) -> None:
    result = run(layout_script(token_data), tmp_path, {**DEFAULT_SETUP, "locked": True})
    assert result["prints"][0].startswith("graphite-blue: erro:")
    assert [panel["removed"] for panel in result["panels"]] == [False]
    assert len(result["panels"]) == 1
    assert all(not w["removed"] for d in result["desktops"] for w in d["widgets"])


def test_glass_and_solid_layouts_are_identical(token_data: dict[str, Any]) -> None:
    glass = layout_script(token_data, "Glass")
    solid = layout_script(token_data, "Solid")
    assert glass.splitlines()[1:] == solid.splitlines()[1:]


CLEAR_ONLY = "var gbgClearOnly = true;\n"


def test_clear_only_pass_removes_only_the_desktop_widgets(token_data: dict[str, Any], tmp_path: Path) -> None:
    setup = {
        **DEFAULT_SETUP,
        "desktops": [
            {"screen": 0, "widgets": ["org.kde.plasma.notes", "org.graphiteblue.clock", "org.graphiteblue.weather"]},
            {"screen": 1, "widgets": ["org.graphiteblue.clock"]},
        ],
    }
    result = run(CLEAR_ONLY + layout_script(token_data), tmp_path, setup)
    assert result["prints"] == ["graphite-blue: área de trabalho limpa"]
    assert [panel["removed"] for panel in result["panels"]] == [False]
    first, second = result["desktops"]
    assert types(first["widgets"]) == ["org.kde.plasma.notes"]
    assert types(second["widgets"]) == ["org.graphiteblue.clock"]


@pytest.mark.parametrize("problem", ["locked", "missing"])
def test_clear_only_pass_refuses_like_the_full_run(token_data: dict[str, Any], tmp_path: Path, problem: str) -> None:
    setup: dict[str, Any] = {**DEFAULT_SETUP, "desktops": [{"screen": 0, "widgets": ["org.kde.plasma.weather"]}]}
    if problem == "locked":
        setup["locked"] = True
    else:
        setup["widgetTypes"] = ["org.kde.plasma.kickoff"]
    result = run(CLEAR_ONLY + layout_script(token_data), tmp_path, setup)
    assert result["prints"][0].startswith("graphite-blue: erro:")
    assert all(not w["removed"] for d in result["desktops"] for w in d["widgets"])


@pytest.mark.parametrize("visibility", ["dodge", "always"])
@pytest.mark.parametrize("position", ["bottom", "left", "right"])
def test_desktop_cards_sit_on_the_grid_without_overlapping(
    token_data: dict[str, Any], tmp_path: Path, position: str, visibility: str
) -> None:
    result = run(layout_script(token_data, dock={"position": position, "visibility": visibility}), tmp_path)
    added = [w for w in result["desktops"][0]["widgets"] if w["geometry"] and not w["removed"]]
    rects = [tuple(w["geometry"]) for w in added]
    assert len(rects) == 5
    # O Plasma arredonda para 16 px a partir do canto da área útil; fora da grade, o
    # espaçamento planejado mudaria.
    assert all(value % 16 == 0 for rect in rects for value in rect), rects
    # Área útil: a tela (2560x1080 no harness) menos a barra superior de 36 px e, se o dock
    # fica sempre visível, a espessura dele (48 + 2 x 8).
    dock = 64
    reserved = dock if visibility == "always" else 0
    origin_x = reserved if position == "left" else 0
    origin_y = 36
    edges = {
        "left": 48 + (dock if position == "left" else 0),
        "right": 2560 - 48 - (dock if position == "right" else 0),
        "top": 36 + 48,
        "bottom": 1080 - 48 - (dock if position == "bottom" else 0),
    }
    for index, (x, y, w, h) in enumerate(rects):
        screen_x, screen_y = x + origin_x, y + origin_y
        assert screen_x >= edges["left"] and screen_x + w <= edges["right"], (position, visibility, rects)
        assert screen_y >= edges["top"] and screen_y + h <= edges["bottom"], (position, visibility, rects)
        for ox, oy, ow, oh in rects[index + 1 :]:
            assert x + w <= ox or ox + ow <= x or y + h <= oy or oy + oh <= y, "cartões sobrepostos"
    columns: dict[int, list[tuple[int, int]]] = {}
    for x, y, _, h in rects:
        columns.setdefault(x, []).append((y, h))
    for cards in columns.values():
        cards.sort()
        assert [b[0] - (a[0] + a[1]) for a, b in itertools.pairwise(cards)] == [16] * (len(cards) - 1)


def test_dock_command_moves_panels_with_either_dock(tmp_path: Path) -> None:
    setup = {
        **DEFAULT_SETUP,
        "panels": [["org.kde.plasma.kickoff"], ["org.graphiteblue.dock"], ["org.kde.plasma.icontasks"]],
    }
    result = run(dock_script("left"), tmp_path, setup)
    assert result["prints"] == ["graphite-blue: dock 2"]
    assert [panel["location"] for panel in result["panels"]] == ["floating", "left", "left"]


def test_panels_on_other_screens_stay(token_data: dict[str, Any], tmp_path: Path) -> None:
    """A barra e o dock entram na primeira tela: só os painéis dela são trocados."""
    other = {"screen": 1, "widgets": ["org.kde.plasma.icontasks"]}
    result = run(layout_script(token_data), tmp_path, {**DEFAULT_SETUP, "panels": [*DEFAULT_SETUP["panels"], other]})
    assert [(panel["screen"], panel["removed"]) for panel in result["panels"][:2]] == [(0, True), (1, False)]
    assert [panel["screen"] for panel in live_panels(result)] == [1, 0, 0]


@pytest.mark.parametrize(
    ("locale", "language"), [("pt_BR", "pt"), ("de_DE", "de"), ("es_MX", "es"), ("fr_FR", "en"), ("C", "en")]
)
def test_launcher_label_follows_the_plasma_language(
    token_data: dict[str, Any], tmp_path: Path, locale: str, language: str
) -> None:
    """O rótulo do lançador sai no idioma do Plasma; idioma sem tradução, inglês (ADR 0019)."""
    result = run(layout_script(token_data), tmp_path, {**DEFAULT_SETUP, "locale": locale})
    launcher = next(w for w in live_panels(result)[0]["widgets"] if w["type"] == "org.graphiteblue.launcher")
    expected = i18n.translate("Aplicativos", language)
    assert launcher["config"]["General/menuLabel"] == expected
    assert language == "pt" or expected != "Aplicativos"
