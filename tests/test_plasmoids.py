"""Widgets QML (src/plasma/plasmoids/): pacotes gerados, lint e lógica das views.

As views rodam no `qml6 -platform offscreen`, sem sessão Plasma. Os `main.qml`
dependem de módulos do Plasma (sensores, MPRIS, sessões) e só são checados pelo
qmllint aqui; o carregamento real está em docs/testing.md (plasmawindowed --smoke-test).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from matiz import build
from matiz.tokens import parse_tokens
from tests.conftest import SRC_DIR

WIDGETS = (
    "clock",
    "player",
    "system",
    "network",
    "weather",
    "places",
    "session",
    "workspaces",
    "topclock",
    "dock",
    "launcher",
)
PLASMOIDS = "plasma/plasmoids"
QML = next((path for path in (shutil.which("qml6"), "/usr/lib/qt6/bin/qml") if path and Path(path).exists()), None)
QMLLINT_CANDIDATES = (shutil.which("qmllint6"), shutil.which("qmllint"), "/usr/lib/qt6/bin/qmllint")
QMLLINT = next((path for path in QMLLINT_CANDIDATES if path and Path(path).exists()), None)
EMPTY = "\N{EN DASH}"  # valor ausente nas views


def plasmoid_files(token_data: dict[str, Any], mode: str = "glass") -> dict[str, bytes]:
    plan = build.plan(parse_tokens(token_data), SRC_DIR)
    prefix = f"{mode}/{PLASMOIDS}/"
    return {path.removeprefix(prefix): data for path, data in plan.files.items() if path.startswith(prefix)}


def write_plasmoids(token_data: dict[str, Any], target: Path) -> Path:
    for relative, data in plasmoid_files(token_data).items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return target


def ui_dir(root: Path, widget: str) -> Path:
    return root / f"org.graphiteblue.{widget}" / "contents" / "ui"


@pytest.mark.parametrize("mode", ["glass", "solid"])
def test_every_widget_is_a_plasma_applet_named_after_its_folder(token_data: dict[str, Any], mode: str) -> None:
    files = plasmoid_files(token_data, mode)
    folders = {path.split("/", 1)[0] for path in files}
    assert folders == {f"org.graphiteblue.{widget}" for widget in WIDGETS}
    for folder in folders:
        metadata = json.loads(files[f"{folder}/metadata.json"])
        assert metadata["KPackageStructure"] == "Plasma/Applet"
        assert metadata["KPlugin"]["Id"] == folder
        assert metadata["X-Plasma-API-Minimum-Version"] == "6.0"
        for name in ("main.qml", "Style.qml", "Glyph.qml"):
            assert f"{folder}/contents/ui/{name}" in files, (folder, name)
        assert not any(path.endswith(".in") for path in files)


def test_style_comes_from_the_tokens(token_data: dict[str, Any]) -> None:
    token_data["typography"]["ui_family"] = "Fonte de Teste"
    token_data["geometry"]["radius_large"] = 15
    style = plasmoid_files(token_data)["org.graphiteblue.player/contents/ui/Style.qml"].decode("utf-8")
    assert 'readonly property string uiFamily: "Fonte de Teste"' in style
    assert "readonly property int radiusLarge: 15" in style
    colors = re.findall(r'property color \w+: "(#[0-9A-F]{6})"', style)
    assert len(colors) == style.count("property color") and colors


def test_widgets_carry_identical_copies_of_the_shared_files(token_data: dict[str, Any]) -> None:
    files = plasmoid_files(token_data)
    for name in ("Style.qml", "Glyph.qml", "CardHeader.qml", "MenuRow.qml", "MenuLabel.qml"):
        copies = {files[f"org.graphiteblue.{widget}/contents/ui/{name}"] for widget in WIDGETS}
        assert len(copies) == 1, name


def test_every_glyph_used_by_a_widget_exists() -> None:
    glyph = (SRC_DIR / PLASMOIDS / "common/contents/ui/Glyph.qml").read_text(encoding="utf-8")
    defined = set(re.findall(r'^\s+"([a-z-]+)": "', glyph, re.MULTILINE))
    used: set[str] = set()
    for path in (SRC_DIR / PLASMOIDS).rglob("*.qml"):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r'\b(?:glyph|name): "([a-z-]+)"', text))
        ternaries = re.findall(r'\b(?:glyph|name): [^\n]*\? "([a-z-]+)" : "([a-z-]+)"', text)
        used |= {name for pair in ternaries for name in pair}
    assert used, "nenhum glifo encontrado: o padrão de busca está desatualizado"
    assert used <= defined, sorted(used - defined)


@pytest.mark.parametrize("widget", WIDGETS)
def test_compact_widgets_also_declare_a_full_representation(widget: str) -> None:
    # Sem fullRepresentation, o Plasma nunca cria o compactRepresentation: o widget fica vazio na
    # barra (libplasma, AppletQuickItem::init e appletShouldBeExpanded; visto no Plasma 6.8.4).
    text = (SRC_DIR / PLASMOIDS / widget / "contents/ui/main.qml").read_text(encoding="utf-8")
    if re.search(r"^\s+compactRepresentation:", text, re.MULTILINE):
        assert re.search(r"^\s+fullRepresentation:", text, re.MULTILINE), widget


def test_launcher_activation_never_opens_the_plasma_popup() -> None:
    # A tecla Meta emite activated, e o Plasma responde com expanded = true (PlasmoidItem::init).
    # Com o botão direto na barra (fullRepresentation preferida, sem compactRepresentation), o
    # widget já está expandido e só a janela centralizada abre; senão, abre também um popup vazio.
    text = (SRC_DIR / PLASMOIDS / "launcher/contents/ui/main.qml").read_text(encoding="utf-8")
    assert re.search(r"^    preferredRepresentation: fullRepresentation$", text, re.MULTILINE)
    assert not re.search(r"^\s+compactRepresentation:", text, re.MULTILINE)
    assert not re.search(r"^\s+activationTogglesExpanded:", text, re.MULTILINE)


@pytest.mark.skipif(QMLLINT is None, reason="qmllint (Qt 6) não encontrado")
@pytest.mark.parametrize("widget", WIDGETS)
def test_qmllint_has_no_warnings(token_data: dict[str, Any], tmp_path: Path, widget: str) -> None:
    assert QMLLINT is not None
    folder = ui_dir(write_plasmoids(token_data, tmp_path), widget)
    sources = sorted(path.name for path in folder.glob("*.qml"))
    done = subprocess.run(
        [QMLLINT, "--max-warnings", "0", *sources], cwd=folder, capture_output=True, text=True, timeout=120, check=False
    )
    assert done.returncode == 0, done.stdout + done.stderr


# Instancia as views com dados fixos e devolve o resultado das funções delas.
VIEWS_HARNESS = r"""
import QtQuick
import "__ROOT__/org.graphiteblue.clock/contents/ui" as Clock
import "__ROOT__/org.graphiteblue.system/contents/ui" as Sys
import "__ROOT__/org.graphiteblue.network/contents/ui" as Net
import "__ROOT__/org.graphiteblue.workspaces/contents/ui" as Ws
import "__ROOT__/org.graphiteblue.topclock/contents/ui" as Top
import "__ROOT__/org.graphiteblue.weather/contents/ui" as Weather
import "__ROOT__/org.graphiteblue.dock/contents/ui" as Dock
import "__ROOT__/org.graphiteblue.player/contents/ui" as Player

Item {
    Clock.ClockView { id: noon; now: new Date(2026, 11, 15, 12, 0, 0) }
    Clock.ClockView { id: midnight; now: new Date(2026, 11, 15, 0, 0, 0) }
    Sys.SystemView { id: system }
    Net.NetworkView { id: network }
    Net.Sparkline { id: spark; width: 100; height: 40; lineWidth: 2; values: [0, 5, 10] }
    Ws.WorkspacesView { id: last; count: 4; current: 3 }
    Ws.WorkspacesView { id: first; count: 4; current: 0 }
    Ws.WorkspacesView {
        id: wheel; count: 4; current: 1
        property var asked: []
        onActivate: function (index) { asked.push(index); }
    }
    Top.TopClockView { id: top }
    Weather.WeatherData { id: weather }
    Dock.Tile { id: bottomTile; edge: "bottom"; glyph: "trash" }
    Player.PlayerView { id: player; width: 300; hasPlayer: true; canNext: true }
    // Os botões do player (os delegates têm `action`).
    function buttons(item, found) {
        for (var i = 0; i < item.children.length; ++i) {
            var child = item.children[i];
            if (child.action !== undefined && child.usable !== undefined) {
                found.push(child);
            }
            buttons(child, found);
        }
        return found;
    }
    Dock.Tile { id: leftTile; edge: "left"; glyph: "trash" }
    // Resposta real do motor de clima (bbcukmet, Plasma 6.8.4), reduzida.
    property var report: ({
        "Condition Icon": "weather-none-available",
        "Place": "London, Greater London, GB",
        "Short Forecast Day 0": "Hoje|weather-overcast|nuvens finas|15|11|8",
        "Short Forecast Day 1": "qua.|weather-clouds|nuvens fracas|13|6|37",
        "Short Forecast Day 2": "qui.|weather-few-clouds|com períodos de Sol|11|N/A|26",
        "Short Forecast Day 3": "sex.|weather-showers-scattered|chuva fraca|10|7|33",
        "Short Forecast Day 4": "sáb.|weather-snow|neve|1|-2|80",
        "Temperature": 14,
        "Temperature Unit": 6001,
        "Total Weather Days": 5
    })

    Component.onCompleted: {
        var before = buttons(player, []);
        var paused = before.map(function (b) { return [b.glyph, b.usable]; });
        player.playing = true;
        var after = buttons(player, []);
        // Touchpad: quatro pedaços de 30 somam um clique; um clique de roda troca na hora.
        [-30, -30, -30, -30, 120, 60, -60].forEach(wheel.scroll);
        var result = {
            wheel: wheel.asked,
            player: [paused, after.map(function (b) { return b.glyph; }),
                     before.length === after.length && before.every(function (b, i) { return b === after[i]; })],
            progress: [noon.dayProgress, midnight.dayProgress],
            titleCase: noon.titleCase("terça-feira, 15 de dezembro de 2026"),
            percent: [system.percent(NaN), system.percent(23.4), system.percent(99.6)],
            rate: [network.rate(NaN), network.rate(2048), network.rate(1572864)],
            spark: spark.points.map(function (p) { return [p.x, p.y]; }),
            neighbour: [last.neighbour(1), last.neighbour(-1), first.neighbour(-1), first.neighbour(1)],
            tidy: [top.tidy("ter., 15 de dez."), top.tidy("seg, 1 de jan")],
            glyphs: ["weather-clear", "weather-clear-night", "weather-few-clouds-night", "weather-overcast",
                     "weather-showers-scattered-day", "weather-storm", "weather-snow-rain", "weather-mist",
                     "weather-none-available"].map(weather.glyphFor),
            convert: [weather.convert(68, 6002, false), weather.convert(20, 6001, true),
                      weather.convert(273.15, 6000, false), weather.convert("N/A", 6001, false)],
            summary: weather.summary(report, false),
            empty: weather.summary({}, false),
            places: weather.places("bbcukmet|valid|multiple|place|London, Canada, CA|extra|6058560"
                                   + "|place|London, Greater London, GB|extra|2643743", "BBC Weather"),
            noaa: weather.places("noaa|valid|single|place|Paris, Cox Field, TX|extra|", "NOAA"),
            tiles: [[bottomTile.implicitWidth, bottomTile.implicitHeight, bottomTile.tileSize],
                    [leftTile.implicitWidth, leftTile.implicitHeight, leftTile.vertical]],
            invalid: [weather.places("bbcukmet|invalid|single|xyz", "BBC Weather"),
                      weather.places("wettercom|invalid|multiple|place|Lugar|extra|1", "wetter.com")]
        };
        console.log("RESULT " + JSON.stringify(result));
        Qt.quit();
    }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_view_logic(token_data: dict[str, Any], tmp_path: Path) -> None:
    assert QML is not None
    root = write_plasmoids(token_data, tmp_path / "plasmoids")
    harness = tmp_path / "views.qml"
    harness.write_text(VIEWS_HARNESS.replace("__ROOT__", root.as_uri()), encoding="utf-8")
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    # Avisos de QML (binding quebrado, tipo errado) também reprovam.
    assert "org.graphiteblue" not in output, output
    result = json.loads(lines[-1].split("RESULT ", 1)[1])
    assert result["progress"] == [0.5, 0]
    assert result["titleCase"] == "Terça-feira, 15 de Dezembro de 2026"
    assert result["percent"] == [EMPTY, "23%", "100%"]
    assert result["rate"] == [EMPTY, "2.0 KiB/s", "1.5 MiB/s"]
    assert result["spark"] == [[0, 38], [50, 20], [100, 2]]
    assert result["neighbour"] == [0, 2, 3, 1]
    assert result["wheel"] == [2, 0]
    # Play/pause troca o símbolo nos mesmos botões, sem recriá-los.
    assert result["player"] == [
        [["shuffle", True], ["prev", False], ["play", True], ["next", True], ["repeat", True]],
        ["shuffle", "prev", "pause", "next", "repeat"],
        True,
    ]
    assert result["tidy"] == ["Ter, 15 de Dez", "Seg, 1 de Jan"]
    assert result["glyphs"] == ["sun", "moon", "cloud-sun", "cloud", "rain", "storm", "snow", "fog", ""]
    assert result["convert"][:3] == [20, 68, 0]
    assert result["convert"][3] is None  # NaN vira null no JSON
    summary = result["summary"]
    assert {k: summary[k] for k in ("place", "temperature", "condition", "glyph", "high", "low")} == {
        "place": "London",
        "temperature": 14,
        "condition": "Nuvens finas",
        "glyph": "cloud",
        "high": 15,
        "low": 11,
    }
    assert [(d["day"], d["glyph"], d["high"], d["low"]) for d in summary["days"]] == [
        ("Qua", "cloud", 13, 6),
        ("Qui", "cloud-sun", 11, None),
        ("Sex", "rain", 10, 7),
    ]
    assert result["empty"] is None
    assert result["places"] == [
        {
            "place": "London, Canada, CA",
            "provider": "BBC Weather",
            "source": "bbcukmet|weather|London, Canada, CA|6058560",
        },
        {
            "place": "London, Greater London, GB",
            "provider": "BBC Weather",
            "source": "bbcukmet|weather|London, Greater London, GB|2643743",
        },
    ]
    assert result["noaa"] == [
        {"place": "Paris, Cox Field, TX", "provider": "NOAA", "source": "noaa|weather|Paris, Cox Field, TX"}
    ]
    assert result["invalid"] == [[], []]
    # Dock de 48 (layout.dock.icon_size): cartão de 40 e faixa de 8 do lado da borda.
    assert result["tiles"] == [[40, 48, 40], [48, 40, True]]


# O painel do lançador com modelos fixos no lugar dos do Plasma (mesmos papéis).
LAUNCHER_HARNESS = r"""
import QtQuick
import "__ROOT__/org.graphiteblue.launcher/contents/ui" as Launcher

Item {
    width: 800; height: 600
    ListModel {
        id: all
        ListElement { display: "Arquivos"; description: "Gerenciador de arquivos"; decoration: "folder" }
        ListElement { display: "Editor"; description: "Editor de texto"; decoration: "kate" }
        ListElement { display: "Música"; description: ""; decoration: "audio" }
        ListElement { display: "Navegador"; description: "Web"; decoration: "firefox" }
        ListElement { display: "Terminal"; description: "Linha de comando"; decoration: "konsole" }
    }
    ListModel {
        id: dev
        ListElement { display: "Editor"; description: "Editor de texto"; decoration: "kate" }
    }
    ListModel {
        id: found
        ListElement { display: "Configurações da tela"; description: "Monitores"; decoration: "video-display" }
        ListElement { display: "Spectacle"; description: "Captura de tela"; decoration: "spectacle" }
    }
    ListModel { id: nothing }
    ListModel {
        id: web
        ListElement { display: "Pesquisar em DuckDuckGo por tela"; description: ""; decoration: "text-html" }
    }
    ListModel {
        id: site
        ListElement { display: "Ir para https://kde.org"; description: ""; decoration: "text-html" }
    }
    Launcher.LauncherView {
        id: view
        anchors.fill: parent
        tabs: [{ label: "Todos", model: all }, { label: "Desenvolvimento", model: dev }]
        results: found
        web: web
        property var log: []
        onLaunched: function (model, row) { log.push([model === all ? "all" : model === dev ? "dev" : "found", row]); }
        onOptionLaunched: function (kind) { log.push([kind]); }
        onCloseRequested: log.push(["close"])
    }
    // O item marcado pela grade (o que tem `highlighted` verdadeiro).
    function highlighted(item) {
        for (var i = 0; i < item.children.length; ++i) {
            var child = item.children[i];
            if (child.highlighted === true && child.title !== undefined) {
                return child.title;
            }
            var inner = highlighted(child);
            if (inner !== "") {
                return inner;
            }
        }
        return "";
    }
    Component.onCompleted: {
        view.reset();
        var r = {};
        r.start = [view.count, view.currentIndex, highlighted(view)];
        view.launchCurrent();  // nada marcado: não abre nada
        view.move(1); view.move(3); view.move(3);
        r.moved = [view.currentIndex, highlighted(view)];
        view.move(-10);
        r.clamped = view.currentIndex;
        view.move(4);
        view.launchCurrent();
        view.cycleTab(1);
        r.tab = [view.currentTab, view.count, view.currentIndex];
        view.launchCurrent();
        view.cycleTab(1);
        r.wrapped = view.currentTab;
        view.cycleTab(-1);
        r.back = view.currentTab;
        view.query = "tela";
        r.search = [view.count, view.currentIndex, highlighted(view)];
        view.launchCurrent();
        // Enter antes de a busca nova terminar: espera e abre o primeiro resultado dela.
        view.resultsReady = false;
        view.query = "spec";
        view.launchCurrent();
        r.pending = [view.log.length, view.pendingLaunch];
        view.resultsReady = true;
        // Busca trocada depois do Enter: o Enter pendente é descartado.
        view.resultsReady = false;
        view.launchCurrent();
        view.query = "outra";
        view.resultsReady = true;
        // Busca na web: seta para cima da primeira linha marca a opção; para baixo, volta à grade.
        view.query = "tela";
        view.move(1);
        view.up();
        r.webUp = [view.optionIndex, view.markedOption, highlighted(view)];
        view.enter(0);
        view.down();
        r.webDown = [view.optionIndex, view.markedOption, highlighted(view)];
        view.enter(Qt.ControlModifier);  // Ctrl+Enter: sempre a web
        // Endereço digitado: o endereço primeiro, depois a web; esquerda e direita trocam.
        view.location = site;
        view.query = "kde.org";
        r.options = view.options;
        view.up();
        view.side(1);
        r.right = view.markedOption;
        view.side(1);
        r.clampRight = view.markedOption;
        view.side(-1);
        r.left = view.markedOption;
        view.enter(0);
        view.enter(Qt.ControlModifier);
        // Sem aplicativo encontrado, Enter abre a primeira opção: o endereço; sem endereço, a web.
        view.results = nothing;
        r.alone = view.markedOption;
        view.enter(0);
        view.location = null;
        r.aloneWeb = view.markedOption;
        view.enter(0);
        // Opções ainda sendo montadas: Enter espera e abre a primeira da busca nova.
        view.locationReady = false;
        view.query = "tel";
        view.enter(0);
        r.optPending = [view.log.length, view.pendingOption];
        view.locationReady = true;
        view.results = found;
        view.query = "";
        r.noOptions = [view.options.length, view.markedOption];
        view.launchOption("web");  // busca vazia: nada
        r.cleared = [view.count, view.currentTab];
        view.closeRequested();
        r.log = view.log;
        r.size = [view.implicitWidth, view.implicitHeight];
        console.log("RESULT " + JSON.stringify(r));
        Qt.quit();
    }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_launcher_view_logic(token_data: dict[str, Any], tmp_path: Path) -> None:
    assert QML is not None
    root = write_plasmoids(token_data, tmp_path / "plasmoids")
    harness = tmp_path / "launcher.qml"
    harness.write_text(LAUNCHER_HARNESS.replace("__ROOT__", root.as_uri()), encoding="utf-8")
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    assert "org.graphiteblue" not in output, output
    result = json.loads(lines[-1].split("RESULT ", 1)[1])
    # Ao abrir, nada marcado; o teclado marca, andando de linha em linha (3 colunas) sem sair da grade.
    assert result["start"] == [5, 0, ""]
    assert result["moved"] == [4, "Terminal"]
    assert result["clamped"] == 0
    # Tab troca de aba e volta ao primeiro item; dá a volta nas duas direções.
    assert result["tab"] == [1, 1, 0]
    assert (result["wrapped"], result["back"]) == (0, 1)
    # Busca: mostra os resultados com o primeiro marcado; limpa e volta à aba.
    assert result["search"] == [2, 0, "Configurações da tela"]
    assert result["cleared"] == [1, 1]
    assert result["pending"] == [3, True]
    assert result["webUp"] == [0, "web", ""]
    assert result["webDown"] == [-1, "", "Spectacle"]  # volta ao item onde estava
    assert result["options"] == ["location", "web"]
    assert (result["right"], result["clampRight"], result["left"]) == ("web", "web", "location")
    assert (result["alone"], result["aloneWeb"]) == ("location", "web")
    assert result["optPending"] == [10, "first"]
    assert result["noOptions"] == [0, ""]
    assert result["log"] == [
        ["all", 4],
        ["dev", 0],
        ["found", 0],
        ["found", 0],
        ["web"],
        ["web"],
        ["location"],
        ["web"],
        ["location"],
        ["web"],
        ["web"],
        ["close"],
    ]
    style = token_data["geometry"]
    assert result["size"][0] == 3 * 224 + 2 * 2 * style["spacing_unit"]


# A janela do lançador numa segunda tela, à direita da primeira: o Dialog mede 0 por 0 até abrir.
DIALOG_HARNESS = """
import QtQuick
import QtQuick.Window
import "__ROOT__/org.graphiteblue.launcher/contents/ui" as Launcher

Window {
    visible: true
    width: 100
    height: 100

    Launcher.CenteredDialog {
        id: dialog
        area: Qt.rect(2560, 0, 2560, 1080)
        mainItem: Rectangle { id: content; width: 700; height: 400 }
    }
    // O canto da janela onde o centro de `area` pede, para o tamanho que ela tem agora.
    function expected() {
        return [Math.round(dialog.area.x + (dialog.area.width - dialog.width) / 2),
                Math.round(dialog.area.y + (dialog.area.height - dialog.height) / 2)];
    }
    function state() {
        return [dialog.x, dialog.y].concat(expected());
    }
    Timer {
        interval: 100
        running: true
        onTriggered: {
            const r = {};
            r.before = [dialog.width, dialog.height];
            dialog.centerAndShow();
            r.first = state();
            r.size = [dialog.width, dialog.height];
            dialog.visible = false;
            dialog.centerAndShow();
            r.again = state();
            dialog.area = Qt.rect(0, 0, 1920, 1080);  // outra tela com a janela aberta
            r.moved = state();
            content.width = 500;  // conteúdo menor com a janela aberta: a janela acompanha no ciclo seguinte
            after.r = r;
            after.start();
        }
    }
    Timer {
        id: after
        property var r
        interval: 300
        onTriggered: {
            r.resized = state();
            console.log("RESULT " + JSON.stringify(r));
            Qt.quit();
        }
    }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_launcher_window_is_centered_from_the_first_opening(token_data: dict[str, Any], tmp_path: Path) -> None:
    assert QML is not None
    root = write_plasmoids(token_data, tmp_path / "plasmoids")
    harness = tmp_path / "dialog.qml"
    harness.write_text(DIALOG_HARNESS.replace("__ROOT__", root.as_uri()), encoding="utf-8")
    home = tmp_path / "home"
    env = {
        **os.environ,
        "QT_FORCE_STDERR_LOGGING": "1",
        "QT_QPA_PLATFORM": "offscreen",
        "LC_ALL": "C.UTF-8",
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "XDG_STATE_HOME": str(home / ".local/state"),
    }
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    assert "org.graphiteblue" not in output, output
    result = json.loads(lines[-1].split("RESULT ", 1)[1])
    # Antes de abrir, o Dialog não sabe o próprio tamanho; ao abrir, conteúdo mais moldura.
    assert result["before"] == [0, 0]
    width, height = result["size"]
    assert width > 700 and height > 400, result["size"]
    for step in ("first", "again", "moved", "resized"):
        x, y, want_x, want_y = result[step]
        assert (x, y) == (want_x, want_y), (step, result[step])
    assert result["moved"][0] < 1920 <= result["first"][0]
    assert result["resized"][2] > result["moved"][2]  # mais estreita: o canto vai para a direita


# Texto de fora (nome de app, título de mídia, nome da rede) com HTML: os widgets o mostram como
# texto puro. No modo padrão, o Text do QML interpretaria o HTML e buscaria a imagem na rede.
HTML_HARNESS = r"""
import QtQuick
import "__ROOT__/org.graphiteblue.launcher/contents/ui" as Launcher
import "__ROOT__/org.graphiteblue.player/contents/ui" as Player
import "__ROOT__/org.graphiteblue.network/contents/ui" as Net

Item {
    width: 800; height: 600
    property string bad: "<b>x</b><img src='__URL__'>"
    ListModel { id: none }
    ListModel { id: apps }
    Launcher.AppCard { width: 220; height: 64; title: bad; description: bad }
    Launcher.LauncherView {
        width: 700; height: 450
        tabs: [{ label: bad, model: apps }]
        results: none
        web: apps
        location: apps
        Component.onCompleted: query = bad
    }
    Launcher.CardHeader { width: 300; title: bad; detail: bad }
    Player.PlayerView { width: 300; hasPlayer: true; title: bad; artist: bad; album: bad }
    Net.NetworkView { width: 300; connection: bad }
    Component.onCompleted: apps.append({ display: bad, description: bad, decoration: "" })
    Timer { interval: 1500; running: true; onTriggered: { console.log("RESULT done"); Qt.quit(); } }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_outside_text_is_never_html(token_data: dict[str, Any], tmp_path: Path) -> None:
    import http.server
    import threading

    assert QML is not None
    requests: list[str] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            self.send_response(404)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        root = write_plasmoids(token_data, tmp_path / "plasmoids")
        harness = tmp_path / "html.qml"
        url = f"http://127.0.0.1:{server.server_port}/x.png"
        harness.write_text(HTML_HARNESS.replace("__ROOT__", root.as_uri()).replace("__URL__", url), encoding="utf-8")
        env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
        done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    finally:
        server.shutdown()
        server.server_close()
    output = done.stdout + done.stderr
    assert done.returncode == 0 and "RESULT done" in output, output
    assert "org.graphiteblue" not in output, output
    assert requests == [], requests
