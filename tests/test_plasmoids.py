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
    "power",
    "workspaces",
    "topclock",
    "dock",
    "launcher",
    "sound",
    "connection",
    "controlcenter",
    "appicons",
    "notifications",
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
        # `icon.name` é um ícone do tema de ícones, não um glifo.
        used |= set(re.findall(r'(?<![.\w])(?:glyph|name): "([a-z-]+)"', text))
        ternaries = re.findall(r'(?<![.\w])(?:glyph|name): [^\n]*\? "([a-z-]+)" : "([a-z-]+)"', text)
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


# Os widgets de status da barra (som, rede e as configurações rápidas) com modelos falsos, nos
# papéis do Plasma: nenhum toca o PulseAudio, o NetworkManager, o BlueZ ou o D-Bus.
STATUS_HARNESS = """
import QtQuick
import QtQuick.Window
import "__ROOT__/org.graphiteblue.sound/contents/ui" as Snd
import "__ROOT__/org.graphiteblue.connection/contents/ui" as Con
import "__ROOT__/org.graphiteblue.controlcenter/contents/ui" as Cc
import "__ROOT__/org.graphiteblue.power/contents/ui" as Pow
import "__ROOT__/org.graphiteblue.sound/contents/ui/Sound.js" as Sound
import "__ROOT__/org.graphiteblue.connection/contents/ui/Connection.js" as Net
import "__ROOT__/org.graphiteblue.controlcenter/contents/ui/Control.js" as Control
import "__ROOT__/org.graphiteblue.controlcenter/contents/ui/Notices.js" as Notices
import "__ROOT__/org.graphiteblue.controlcenter/contents/ui/Settings.js" as Settings
import "__ROOT__/org.graphiteblue.connection/contents/ui/Strings.js" as S

Window {
    width: 1100; height: 700; visible: true
    property var log: []
    ListModel {
        id: sinks
        ListElement { Name: "a"; Description: "Interno" }
        ListElement { Name: "b"; Description: "Fone" }
    }
    ListModel {
        id: nets
        ListElement { Name: "Cabo"; Section: "Conectado"; ConnectionState: 2; Type: 13; ConnectionPath: "/c/1" }
        ListElement { Name: "Casa"; Section: "Disponível"; ConnectionState: 1; Type: 14; ConnectionPath: "" }
    }
    ListModel {
        id: screens
        ListElement { displayName: "display0"; label: "Monitor"; brightness: 7000; maxBrightness: 10000 }
    }
    ListModel {
        id: devs
        ListElement { Name: "Fone"; Paired: true; Connected: true }
        ListElement { Name: "Vizinho"; Paired: false; Connected: false }
    }
    Cc.BarButton { id: single; glyph: "bell" }
    Cc.BarButton {
        id: pill
        glyphs: [{ name: "ethernet", dimmed: false }, { name: "volume", dimmed: true },
                 { name: "power", dimmed: false }]
    }
    Row {
        Snd.SoundView {
            id: sound; width: 300; hasOutput: true; outputLevel: 0.62; outputs: sinks; currentOutput: "b"
            onOutputMoved: function (v) { log.push(["volume", v]); }
            onOutputMuteToggled: log.push(["mute"])
            onOutputChosen: function (device, row) { log.push(["output", row, device]); }
        }
        Con.ConnectionView {
            id: net; width: 300; connections: nets
            onToggled: function (c) { log.push(["toggle", c.Name, c.ConnectionPath]); }
            onWirelessToggled: function (on) { log.push(["wifi", on]); }
        }
        Pow.PowerView {
            id: power; width: 240; canLogout: false
            onTriggered: function (action) { log.push(["power", action]); }
        }
        Cc.QuickSettingsView {
            id: cc; width: 360; displays: screens; profiles: ["balanced", "power-saver"]; activeProfile: "balanced"
            hasSound: true; soundLevel: 0.5; outputs: sinks; currentOutput: "a"; hasInput: true
            hasNetwork: true; networkGlyph: "ethernet"; networkConnected: true; networkName: "Cabo"; connections: nets
            hasBluetooth: true; bluetoothEnabled: true; bluetoothConnected: 1; bluetoothName: "Fone"
            bluetoothDevices: devs
            hasMedia: true; mediaTitle: "Faixa"
            onProfileChosen: function (p) { log.push(["profile", p]); }
            onBrightnessSet: function (name, value) { log.push(["brightness", name, value]); }
            onDndToggled: log.push(["dnd"])
            onNightToggled: log.push(["night"])
            onNetworkToggled: log.push(["network"])
            onNetworkMenuOpened: log.push(["scan"])
            onConnectionToggled: function (c) { log.push(["connection", c.Name]); }
            onBluetoothToggled: log.push(["bluetooth"])
            onDeviceToggled: function (device) { log.push(["device", device]); }
            onOutputChosen: function (device, row) { log.push(["pill-output", row]); }
            onSoundMoved: function (value) { log.push(["pill-volume", value]); }
            onOverAmplifyToggled: function (on) { log.push(["overAmplify", on]); }
            onSettingsRequested: function (module) { log.push(["settings", module]); }
        }
    }
    function find(item, name) {
        if (item.objectName === name) return item;
        const kids = item.children || [];
        for (let i = 0; i < kids.length; i++) { const f = find(kids[i], name); if (f) return f; }
        if (item.contentItem) { const f = find(item.contentItem, name); if (f) return f; }
        return null;
    }
    Timer {
        interval: 300; running: true
        onTriggered: {
            const r = {};
            r.sound = [Sound.glyphFor(0, false), Sound.glyphFor(0.3, false), Sound.glyphFor(0.5, false),
                       Sound.glyphFor(0.8, true)];
            r.net = [Net.glyphFor("network-wired-activated", false), Net.glyphFor("network-wireless-60-locked", true),
                     Net.glyphFor("network-disconnect", true), Net.glyphFor("network-disconnect", false),
                     Net.glyphFor("network-wired-disconnected", true), Net.glyphFor("network-vpn", false)];
            // Roda: 5% por passo até o limite; subir no limite (ou acima, posto por outro programa) não faz nada.
            r.wheel = [Sound.stepLevel(0.5, 0.05, 1), Sound.stepLevel(1, 0.05, 1), Sound.stepLevel(1.2, 0.05, 1),
                       Sound.stepLevel(1.2, -0.05, 1), Sound.stepLevel(1, 0.1, 1.5), Sound.stepLevel(0.02, -0.05, 1),
                       Sound.stepLevel(0.5, 0, 1)];
            // Nível de um aparelho (a regra comum da barra e das Configurações): limite, mudo e
            // um volume já acima do limite que só desce.
            const dev = (volume, muted, writable) => ({ volume: volume, muted: muted, volumeWritable: writable });
            const devs = [dev(32768, true, true), dev(65536, false, true), dev(78643, false, true),
                          dev(78643, false, true), dev(32768, false, false)];
            Sound.setLevel(devs[0], 0.75, 1);
            Sound.setLevel(devs[1], 1.4, 1);
            Sound.setLevel(devs[2], 1.1, 1);
            Sound.setLevel(devs[3], 1.4, 1.5);
            Sound.setLevel(devs[4], 1, 1);
            Sound.setLevel(null, 1, 1);
            r.setLevel = devs.map(d => [d.volume, d.muted]);
            r.settings = [Settings.command(""), Settings.command("kcm_pulseaudio"), Settings.command("kcm; rm -rf ~"),
                          Settings.moduleFromUrl("file:///usr/share/applications/kcm_pulseaudio.desktop"),
                          Settings.moduleFromUrl("file:///usr/share/applications/org.kde.konsole.desktop"),
                          Settings.moduleFromUrl("")];
            r.next = [Control.nextProfile(["power-saver", "balanced"], "balanced"),
                      Control.nextProfile(["performance", "power-saver", "balanced"], "performance"),
                      Control.nextProfile(["balanced"], "balanced")];
            r.night = [Control.nightState(false, true, false), Control.nightState(true, false, false),
                       Control.nightState(true, true, true), Control.nightState(true, true, false)];
            const now = new Date(2026, 11, 16, 12, 0);
            r.dnd = [Notices.dndActive(new Date(2026, 11, 16, 13, 0), false, now),
                     Notices.dndActive(new Date(2026, 11, 16, 11, 0), false, now),
                     Notices.dndActive(new Date(NaN), false, now), Notices.dndActive(new Date(NaN), true, now)];
            // Mídia: tocar troca o botão no lugar (o mesmo objeto, com o foco do teclado).
            const play = find(cc, "media-playPause");
            const playName = play.Accessible.name;
            cc.mediaPlaying = true;
            r.media = [find(cc, "media-playPause") === play, playName, play.Accessible.name];
            cc.mediaPlaying = false;
            // Som: o controle avisa o valor novo; a linha da saída em uso tem a marca.
            const out = find(sound, "output");
            out.step(0.05);
            out.glyphClicked();
            r.checked = [find(sound, "output0").checked, find(sound, "output1").checked];
            find(sound, "output0").activated();
            // Rede: a linha ligada tem a marca; a que está ligando diz "Conectando…".
            r.rows = [find(net, "connection0").checked, find(net, "connection1").detail === S.t("Conectando…")];
            r.wifiSwitch = find(net, "wifiSwitch").visible;
            find(net, "connection1").activated();
            // Barra: um glifo só é o botão quadrado de sempre; vários viram a pílula.
            r.bar = [single.implicitWidth, single.pill, pill.implicitWidth, pill.pill];
            r.rows = r.rows.concat([JSON.stringify(Control.rows([1, 2, 3], 2))]);
            // Configurações rápidas: brilho absoluto e nunca zero; energia passa ao próximo perfil.
            const light = find(cc, "brightness-display0");
            light.moved(0);
            light.moved(0.5);
            r.tiles = cc.tileKeys;
            r.network = [find(cc, "network").title, find(cc, "network").subtitle, find(cc, "network").checked];
            r.bluetooth = find(cc, "bluetooth").subtitle;
            find(cc, "energy").clicked();
            find(cc, "network").clicked();
            // A seta abre a lista embaixo da linha do botão; outra seta troca a lista.
            find(cc, "network").menuClicked();
            r.networkMenu = [cc.menu, find(cc, "networkMenu") !== null, find(cc, "network").menuOpen];
            // A lista de conexões cria as linhas quando o layout lhe dá altura, no quadro seguinte.
            partial = r;
            later.start();
        }
    }
    property var partial: null
    Timer {
        id: later
        interval: 100
        onTriggered: {
            const r = partial;
            // Mudar o estado (conectando) não refaz o botão nem a lista aberta.
            const tileBefore = find(cc, "dnd");
            const menuBefore = find(cc, "networkMenu");
            cc.networkConnecting = true;
            cc.dndActive = true;
            r.stableTiles = [find(cc, "dnd") === tileBefore, find(cc, "networkMenu") === menuBefore,
                             find(cc, "dnd").checked, find(cc, "network").subtitle];
            cc.networkConnecting = false;
            cc.dndActive = false;
            // Com placa Wi-Fi, o botão é o do Wi-Fi: o que ele mostra é o que o clique muda.
            cc.wirelessAvailable = true;
            r.wifiTile = [find(cc, "network").title, find(cc, "network").subtitle, find(cc, "network").checked];
            cc.wirelessEnabled = true;
            r.wifiTile.push(find(cc, "network").subtitle, find(cc, "network").checked);
            cc.wirelessAvailable = false;
            find(cc, "connection1").activated();
            find(cc, "bluetooth").menuClicked();
            r.bluetoothMenu = [cc.menu, find(cc, "networkMenu") === null, find(cc, "device0") !== null,
                               find(cc, "device1") === null, find(cc, "noDevices").visible];
            find(cc, "device0").activated();
            find(cc, "energy").menuClicked();
            find(cc, "profile-power-saver").activated();
            find(cc, "energy").menuClicked();
            r.closed = cc.menu;
            find(cc, "soundMenuButton").clicked();
            r.soundMenu = [find(cc, "soundMenu").visible, find(cc, "output0").checked, find(cc, "input").visible];
            find(cc, "output1").activated();
            // Volume acima de 100%: a linha avisa; o controle vai até `soundMaximum`, com a marca do 100%.
            find(cc, "overAmplify").activated();
            const loud = find(cc, "sound");
            r.overAmplify = [find(cc, "overAmplify").visible, find(loud, "fullMark").visible];
            cc.soundLevel = 1;
            loud.step(0.05);
            cc.soundMaximum = 1.5;
            cc.soundLevel = 1.45;
            loud.step(0.1);
            r.overAmplify.push(find(loud, "fullMark").visible, loud.shown);
            // Acima do limite (outro programa pôs 120% com o limite em 100%): o número é o real.
            cc.soundMaximum = 1;
            cc.soundLevel = 1.2;
            r.overAmplify.push(find(loud, "percent").text, loud.shown);
            // Subir ali não abaixa para 100%: nada é pedido.
            const before = log.length;
            loud.step(0.05);
            loud.step(0);
            r.overAmplify.push(log.length - before);
            // Sem placa Wi-Fi, o botão aceso é o da rede toda (o que o clique desliga), mesmo sem cabo.
            cc.networkConnected = false;
            r.wiredOff = [find(cc, "network").checked];
            cc.networkingEnabled = false;
            r.wiredOff.push(find(cc, "network").checked);
            cc.networkingEnabled = true;
            cc.networkConnected = true;
            // A engrenagem da ponta direita: as ações que a sessão permite.
            r.power = ["lock", "logout", "reboot", "shutdown"].map(function (a) {
                return find(power, "power-" + a).visible;
            });
            find(power, "power-shutdown").activated();
            // Sem os botões redondos de captura, configurações, bloquear e desligar (ficam na engrenagem).
            r.roundButtons = ["screenshot", "settings", "lock", "power", "powerMenu"].map(function (name) {
                return find(cc, name) !== null;
            });
            cc.profiles = ["balanced"];
            r.energyAlone = cc.tileKeys.indexOf("energy");
            r.log = log;
            console.log("RESULT " + JSON.stringify(r));
            Qt.quit();
        }
    }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_status_widgets_logic(token_data: dict[str, Any], tmp_path: Path) -> None:
    assert QML is not None
    root = write_plasmoids(token_data, tmp_path / "plasmoids")
    harness = tmp_path / "status.qml"
    harness.write_text(STATUS_HARNESS.replace("__ROOT__", root.as_uri()), encoding="utf-8")
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    assert "org.graphiteblue" not in output, output
    result = json.loads(lines[-1].split("RESULT ", 1)[1])
    assert result["sound"] == ["volume-none", "volume", "volume-high", "volume-off"]
    assert result["net"] == ["ethernet", "wifi", "wifi-off", "ethernet-off", "ethernet-off", "globe"]
    assert result["next"] == ["power-saver", "power-saver", ""]
    assert result["media"] == [True, "Tocar", "Pausar"]
    assert result["wheel"] == [0.55, -1, -1, 1.15, 1.1, 0, -1]
    # As Configurações do Matiz, ou as do KDE sem elas; um nome de módulo estranho não chega ao shell.
    matiz, kde = (
        "if command -v matiz-settings >/dev/null; then kstart -- matiz-settings",
        "else kstart -- systemsettings",
    )
    assert result["settings"] == [
        f"{matiz}; {kde}; fi",
        f"{matiz} --module kcm_pulseaudio; {kde} kcm_pulseaudio; fi",
        f"{matiz}; {kde}; fi",
        "kcm_pulseaudio",
        "",
        "",
    ]
    # 75% tira o mudo; acima do limite não passa; 120% posto por outro programa desce para 110%
    # (não pula para 100%); com 150% liberado, vai a 140%; sem escrita, nada muda.
    assert result["setLevel"] == [[49152, False], [65536, False], [72090, False], [91750, False], [32768, False]]
    assert result["night"] == ["unavailable", "off", "paused", "on"]
    assert result["dnd"] == [True, False, False, True]
    assert result["checked"] == [False, True]
    assert result["rows"] == [True, True, "[[1,2],[3]]"]
    assert result["wifiSwitch"] is False  # sem placa Wi-Fi, sem interruptor
    assert result["bar"] == [28, False, 3 * 16 + 4 * 8, True]
    assert result["tiles"] == ["network", "bluetooth", "energy", "night", "dnd"]  # sem rádio: sem modo avião
    assert result["network"] == ["Cabeada", "Cabo", True]
    assert result["bluetooth"] == "Fone"
    assert result["stableTiles"] == [True, True, True, "Conectando…"]
    # Cabo ligado e Wi-Fi desligado: o botão diz "Desligado" e fica apagado; ligado, sem rede Wi-Fi.
    assert result["wifiTile"] == ["Wi-Fi", "Desligado", False, "Ligado", True]
    assert result["networkMenu"] == ["network", True, True]
    # Só os pareados: o vizinho achado na busca nem ganha linha; com um pareado, sem o aviso de vazio.
    assert result["bluetoothMenu"] == ["bluetooth", True, True, True, False]
    assert result["closed"] == ""
    assert result["soundMenu"] == [True, True, True]
    assert result["overAmplify"] == [True, False, True, 1.45, "120%", 1, 0]
    assert result["wiredOff"] == [True, False]
    assert result["roundButtons"] == [False, False, False, False, False]
    assert result["power"] == [True, False, True, True]
    assert result["energyAlone"] == -1
    assert result["log"] == [
        ["volume", 0.67],
        ["mute"],
        ["output", 0, None],
        ["toggle", "Casa", ""],
        ["brightness", "display0", 1],
        ["brightness", "display0", 5000],
        ["profile", "power-saver"],
        ["network"],
        ["scan"],
        ["connection", "Casa"],
        ["device", None],
        ["profile", "power-saver"],
        ["pill-output", 1],
        ["overAmplify", True],
        ["pill-volume", 1.5],
        ["power", "shutdown"],
    ]


# Ícones de apps, menu de app, sino e histórico de notificações e o popup do relógio, com modelos
# falsos nos papéis do Plasma (StatusNotifierModel, dbusmenu, notificationmanager).
TRAY_HARNESS = """
import QtQuick
import QtQuick.Window
import "__ROOT__/org.graphiteblue.appicons/contents/ui" as Apps
import "__ROOT__/org.graphiteblue.topclock/contents/ui" as Top
import "__ROOT__/org.graphiteblue.notifications/contents/ui" as Bell
import "__ROOT__/org.graphiteblue.appicons/contents/ui/Tray.js" as Tray
import "__ROOT__/org.graphiteblue.notifications/contents/ui/Notices.js" as Notices
import "__ROOT__/org.graphiteblue.topclock/contents/ui/Calendar.js" as Calendar
import "__ROOT__/org.graphiteblue.topclock/contents/ui/Agenda.js" as Agenda

Window {
    width: 1200; height: 700; visible: true
    property var log: []
    function entry(key, status, builtin) {
        return { key: key, source: builtin ? "" : "org." + key + "/Item", status: status, icon: "x", attentionIcon: "",
                 title: key, subtitle: "", isMenu: key === "Atencao", builtin: builtin,
                 glyph: builtin ? "clipboard" : "" };
    }
    ListModel { id: syncModel }
    ListModel {
        id: clips
        ListElement { display: "olá <b>mundo</b>"; uuid: "u1"; type: 2; starred: false }
        ListElement { display: "file:///tmp/a.txt"; uuid: "u2"; type: 8; starred: true }
    }
    // Um array, como modelo: os papéis de lista (as ações) chegam como listas, como os do Plasma.
    property var notes: [
        { summary: "Nova", body: "a <b>b</b><br>c &amp; d", applicationName: "App", hasDefaultAction: true,
          closable: true, created: new Date(2026, 11, 16, 11, 58), actionNames: [], actionLabels: [] },
        { summary: "Velha", body: "", applicationName: "App", hasDefaultAction: false, closable: true,
          created: new Date(2026, 11, 16, 10, 0), actionNames: ["settings"], actionLabels: ["<b>Personalizar</b>"] }
    ]
    Row {
        Apps.AppIconsView {
            id: icons
            entries: [entry("Ativo", 2, false), entry("Atencao", 3, false), entry("matiz:clipboard", 2, true)]
            onPressed: function (item, button, anchor) { log.push(["press", item.key, button, anchor.trayKey]); }
            onDropped: function (key, place, index) { log.push(["drop", key, place, index]); }
        }
        Apps.OverflowView {
            id: overflow
            entries: [entry("Passivo", 1, false), entry("Outro", 2, false), entry("Terceiro", 3, false)]
            onPressed: function (item, button, anchor) { log.push(["overflow", item.key, button]); }
        }
        Apps.OverflowView { id: emptyOverflow; entries: [] }
        // Barra só com a seta (tudo dentro da bandeja), como logo depois de instalar.
        Apps.AppIconsView { id: emptyBar; entries: []; hiddenCount: 2 }
        Apps.ClipboardView {
            id: clip; width: 360; height: 400; history: clips
            onChosen: function (uuid) { log.push(["chosen", uuid]); }
        }
        Apps.MenuView {
            id: menu; width: 280
            rows: [
                { id: 1, label: "Abrir", enabled: true, separator: false, toggle: "", checked: false, submenu: false },
                { id: 2, label: "", enabled: true, separator: true, toggle: "", checked: false, submenu: false },
                { id: 3, label: "Desligado", enabled: false, separator: false, toggle: "", checked: false,
                  submenu: false },
                { id: 4, label: "Mais", enabled: true, separator: false, toggle: "", checked: false, submenu: true }
            ]
            onTriggered: function (id) { log.push(["trigger", id]); }
            onSubmenuRequested: function (id, label) { log.push(["submenu", id, label]); }
            onBack: log.push(["back"])
        }
        Bell.NotificationsView {
            id: history; width: 360; height: 400; notifications: notes; now: new Date(2026, 11, 16, 12, 0)
            lastRead: new Date(2026, 11, 16, 11, 0); unreadCount: 1
            onOpened: function (row) { log.push(["open", row]); }
            onDismissed: function (row) { log.push(["dismiss", row]); }
            onActionInvoked: function (row, name) { log.push(["action", row, name]); }
            onReadAllRequested: log.push(["readAll"])
        }
        Bell.BellView { id: bell; unread: true }
        Bell.ToastsView {
            id: toasts; notifications: toastModel; defaultTimeout: 5000
            onOpened: function (row) { log.push(["toastOpened", row]); }
            onHidden: function (row) { log.push(["toastHidden", row]); }
        }
        Top.CalendarView {
            id: calendar; width: 280; height: 360; today: new Date(2026, 11, 17, 9, 30); firstDay: 0
            locale: Qt.locale("pt_BR"); marks: ({ "2026-12-24": true })
            onPicked: function (day) { log.push(["picked", day.getDate(), day.getMonth()]); }
        }
        Top.ClockPanel {
            id: panel; width: 330; now: new Date(2026, 11, 17, 9, 30, 15); today: new Date(2026, 11, 17, 12)
            locale: Qt.locale("pt_BR"); place: "Rio <b>de</b> Janeiro"; temperature: 27.4
            reminders: ["2026-12-17T15:00|Organizar <b>arquivos</b>", "2026-12-17T09:30|Revisão",
                        "2026-12-18T08:00|Outro"]
            onRemindersEdited: function (list) { log.push(["reminders", list]); }
        }
    }
    ListModel {
        id: toastModel
        ListElement {
            summary: "Oi <b>x</b>"; body: "a &amp; b"; applicationName: "App"; hasDefaultAction: true; closable: true
            timeout: -1; type: 1; jobState: 0; percentage: 0
        }
        ListElement {
            summary: "Cópia"; body: ""; applicationName: "Dolphin"; hasDefaultAction: false; closable: true
            timeout: 0; type: 2; jobState: 1; percentage: 40; killable: true; suspendable: true
        }
    }
    QtObject {
        id: fakeSettings
        property date notificationsInhibitedUntil: new Date(NaN)
        property bool notificationsInhibitedByApplication: false
        property var calls: []
        function revokeApplicationInhibitions() { calls.push("revoke"); }
        function save() { calls.push("save"); }
    }
    function find(item, name) {
        if (item.objectName === name) return item;
        const kids = item.children || [];
        for (let i = 0; i < kids.length; i++) { const f = find(kids[i], name); if (f) return f; }
        if (item.contentItem) { const f = find(item.contentItem, name); if (f) return f; }
        return null;
    }
    Timer {
        interval: 300; running: true
        onTriggered: {
            const r = {};
            r.split = [Tray.splitSource("org.kde.StatusNotifierItem-1-1/StatusNotifierItem"),
                       Tray.splitSource("semcaminho")];
            r.labels = [Tray.cleanLabel("_Abrir"), Tray.cleanLabel("Modo __escuro"), Tray.cleanLabel("a_b__c")];
            r.ids = [Tray.validId("Cachy-Update"), Tray.validId("chrome_status_icon_1"), Tray.validId("x'); y"),
                     Tray.validId(""), Tray.validId("a".repeat(129))];
            r.shown = [Tray.shown(1), Tray.shown(2), Tray.shown(3), Tray.shown(0)];
            r.plain = [Notices.plain("<b>a</b> &lt;b&gt; &quot;x&quot;<br/>y"), Notices.plain(null),
                       Notices.plain("Reunião <importante> 15h"), Notices.plain("x<5 e y>3"),
                       Notices.plain('<a href="https://x">link</a><img src="http://x/y.png"/>'),
                       // O corpo como o servidor do Plasma 6.8.4 o entrega (com o invólucro dele).
                       Notices.plain('<?xml version="1.0"?><html>Hoje, 10:00</html>\\n'),
                       Notices.plain("Atraso <i will be late>"), Notices.plain("<span style='color:red'>r</span>"),
                       Notices.plain("<p>a</p><p>b</p><table><tr><td>c</td><td>d</td></tr></table>")];
            // Um aviso com milhares de "<" sem fechar não pode travar o Plasma.
            const started = Date.now();
            const huge = Notices.plain("<".repeat(200000) + "<b".repeat(100000));
            r.hugePlain = [huge.length <= Notices.TEXT_LIMIT, Date.now() - started < 1000];
            r.icons = [Notices.iconSource("dialog-information", "f"), Notices.iconSource("/usr/share/x.png", "f"),
                       Notices.iconSource("file:///tmp/x.png", "f"),
                       Notices.iconSource("https://exemplo.com/x.png", "f"),
                       Notices.iconSource("", "f")];
            r.visible = icons.shownIds();
            r.attention = find(find(icons, "app-Atencao"), "attention").visible;
            // No Wayland, o arrasto precisa oferecer um tipo de dado, ou a soltura é cancelada.
            const dragData = find(find(icons, "app-Ativo"), "drag").mimeData;
            r.dragData = [dragData.formats.indexOf(Tray.DRAG_TYPE) !== -1,
                          String.fromCharCode(...new Uint8Array(dragData.getDataAsByteArray(Tray.DRAG_TYPE)))];
            r.chevron = [find(icons, "chevron").visible];
            icons.hiddenCount = 3; icons.hiddenAttention = true;
            r.chevron.push(find(icons, "chevron").visible, find(icons, "hiddenAttention").visible);
            // Três células de 28: centros em 14, 42 e 70; a seta vem depois.
            // Na seta, um ícone da barra vai para dentro da bandeja; um do painel fica no fim da barra.
            r.targets = [icons.target("Ativo", 1), icons.target("Ativo", 50),
                         icons.target("Ativo", find(icons, "chevron").x + 5),
                         icons.target("Passivo", find(icons, "chevron").x + 5),
                         emptyBar.target("Passivo", 1)];
            // Arrastando um item do painel sobre a barra: ela abre uma casa vazia, acesa, antes da seta.
            r.slot = [find(icons, "slot").visible, find(icons, "app-Ativo").dragging];
            // Saiu do painel mas ainda não chegou à barra: nada muda na barra.
            icons.incoming = entry("Passivo", 1, false);
            r.slot.push(find(icons, "slot").visible);
            // Sobre a barra, entre o 1º e o 2º ícone: a casa abre ali (x 28), não no fim.
            icons.dropX = 30;
            icons.dropAt = 1;
            r.slot.push(find(icons, "slot").visible, find(icons, "slot").width, find(icons, "slot").trayKey,
                        find(icons, "slot").enabled, find(icons, "slot").x);
            icons.dropX = -1; icons.dropAt = -1; icons.incoming = null;
            find(icons, "app-Atencao").press(Qt.LeftButton);
            find(icons, "app-Atencao").press(Qt.RightButton);
            find(overflow, "app-Outro").press(Qt.LeftButton);
            r.overflow = [overflow.columns, overflow.implicitWidth === 3 * 36 + 2 * overflow.pad,
                          find(emptyOverflow, "hint").visible, find(overflow, "hint").visible];
            // Bandeja: quem vai para onde, e as listas depois de soltar.
            const present = [{ key: "A", status: 2 }, { key: "P", status: 1 },
                             { key: "matiz:clipboard", status: 2, builtin: true }, { key: "B", status: 3 },
                             { key: "mau'", status: 2 }, { key: "A", status: 2 }];
            r.arrange = [Tray.arrange(present, [], []), Tray.arrange(present, ["B", "Fechado", "A"], ["A"])];
            const arranged = Tray.arrange(present, ["B", "Fechado"], ["A"]);
            const config = { bar: ["B", "Fechado"], tray: ["A"] };
            r.move = [Tray.move(config, arranged, "matiz:clipboard", "bar", 0),
                      Tray.move(config, arranged, "B", "tray", 1),
                      Tray.move(config, arranged, "A", "bar", 99),
                      Tray.move(config, arranged, "P", "tray", -3),
                      // Na mesma fila, para a direita: a posição conta o próprio item, que sai dela.
                      Tray.move(config, arranged, "A", "tray", 2),
                      Tray.move(config, arranged, "A", "tray", 1)];
            // Ícones [A, B, B, C]: soltar antes de C é a posição 2 em apps.
            r.keyIndex = [Tray.keyIndex(["A", "B", "B", "C"], 3), Tray.keyIndex(["A", "", "B"], 3),
                          Tray.keyIndex(["A"], -1), Tray.keyIndex(["A", "B"], 99)];
            // A marca: no primeiro ícone do app (nunca entre os dois de B) ou no fim.
            r.iconStart = [Tray.iconStart(["A", "B", "B", "C"], 2), Tray.iconStart(["A", "B", "B", "C"], 1),
                           Tray.iconStart(["A", "", "B"], 1), Tray.iconStart(["A", "B"], 2)];
            r.grid = [Tray.gridIndex(10, 10, 36, 3, 5), Tray.gridIndex(30, 10, 36, 3, 5),
                      Tray.gridIndex(100, 40, 36, 3, 5), Tray.gridIndex(-5, -5, 36, 3, 5),
                      Tray.gridIndex(10, 40, 36, 3, 5)];
            r.keyFor = [Tray.keyFor("Cachy-Update"), Tray.keyFor("Ação/1"), Tray.keyFor(""),
                        Tray.keyFor("matiz:clipboard")];
            r.menuPath = [Tray.menuPathOf("/MenuBar"), Tray.menuPathOf("/NO_DBUSMENU"), Tray.menuPathOf("/"),
                          Tray.menuPathOf(null)];
            // Ids com nome de coisa do JavaScript são ids como os outros.
            r.protoArrange = Tray.arrange([{ key: "constructor", status: 2 }, { key: "__proto__", status: 1 }], [], []);
            // A fila muda só no que mudou: quem fica, fica (move), quem sai, sai.
            Tray.sync(syncModel, ["a", "b", "c"]);
            Tray.sync(syncModel, ["c", "a", "d"]);
            r.sync = [[0, 1, 2].map(i => syncModel.get(i).uid), syncModel.count];
            // Um app novo não refaz os ícones dos outros.
            const ativo = find(icons, "app-Ativo");
            icons.entries = [entry("Novo", 2, false)].concat(icons.entries);
            r.stable = [find(icons, "app-Ativo") === ativo, find(icons, "app-Novo") !== null];
            // Durante um arrasto daqui, a fila fica parada (o ícone arrastado não pode sumir); depois, alcança.
            const withNovo = icons.entries;
            icons.carried = withNovo[0];
            icons.entries = withNovo.slice(1);
            // A casa do app que saiu fica (vazia) até o fim do arrasto.
            r.stable.push(find(icons, "app-") !== null);
            icons.carried = null;
            r.stable.push(find(icons, "app-") === null && find(icons, "app-Novo") === null);
            icons.entries = withNovo;
            r.dropIndex = [Tray.dropIndex([14, 42, 70], 50), Tray.dropIndex([14, 42, 70], 0),
                           Tray.dropIndex([], 10)];
            // Área de transferência: texto puro, busca e a escolha.
            r.clip = [clip.count, find(find(clip, "entry0"), "text").text, find(find(clip, "entry1"), "star").opacity,
                      find(find(clip, "entry0"), "star").opacity];
            find(clip, "entry0").choose();
            find(clip, "search").text = "FILE";
            r.clipSearch = [clip.count];
            find(clip, "search").text = "zzz";
            r.clipSearch.push(clip.count, find(clip, "empty").text);
            // Menu: item comum dispara, desligado e separador não, submenu pede o nível.
            menu.choose(menu.rows[0]);
            menu.choose(menu.rows[1]);
            menu.choose(menu.rows[2]);
            menu.choose(menu.rows[3]);
            r.back = find(menu, "back").visible;
            menu.title = "Mais";
            r.backInSub = find(menu, "back").visible;
            // Um submenu sem título também tem como voltar.
            menu.title = "";
            menu.nested = true;
            r.backInSub = [r.backInSub, find(menu, "back").visible];
            // Notificações: texto puro sem marcas, a hora relativa; abrir só com ação padrão.
            r.body = find(find(history, "notification0"), "body").text;
            r.ago = [history.ago(new Date(2026, 11, 16, 11, 59, 40)), history.ago(new Date(2026, 11, 16, 11, 48)),
                     history.ago(new Date(2026, 11, 16, 9, 5)), history.ago(new Date(NaN))];
            find(history, "notification0").open();
            find(history, "notification1").open();
            // Nova pela regra da contagem do Plasma: lida ou ainda na tela não conta; atualizada depois
            // da leitura conta, mesmo criada antes.
            const late = new Date(2026, 11, 16, 11, 30);
            const early = new Date(2026, 11, 16, 10, 30);
            r.newRule = [history.isNew({ created: late }), history.isNew({ created: late, read: true }),
                         history.isNew({ created: late, expired: false }),
                         history.isNew({ created: early, updated: late }), history.isNew({ created: early }),
                         history.isNew({ created: new Date(NaN) })];
            r.history = [find(history, "newCount").text, find(find(history, "notification0"), "new").visible,
                         find(find(history, "notification1"), "new").visible,
                         find(find(history, "notification0"), "app").text,
                         find(find(history, "notification0"), "actions").visible,
                         find(find(history, "notification1"), "actions").visible,
                         find(find(history, "notification1"), "action0").children[0].text,
                         find(history, "readAll").enabled];
            find(find(history, "notification1"), "action0").children[1].clicked(null);
            find(history, "readAll").clicked();
            history.unreadCount = 0;
            r.history.push(find(history, "newCount").visible, find(history, "readAll").enabled);
            r.bell = [find(bell, "unread").visible, find(bell, "glyph").name];
            bell.quiet = true;
            r.bell.push(find(bell, "unread").visible, find(bell, "glyph").name);
            // Calendário: dezembro de 2026 começa numa terça; com domingo primeiro, dois dias de
            // novembro abrem a grade, e hoje (17) é a casa 18.
            const days = Calendar.monthDays(2026, 11, 0, new Date(2026, 11, 17, 23, 59));
            r.days = [days.length, days[0].day, days[0].inMonth, days[2].day, days[18].today,
                      days.filter(function (d) { return d.today; }).length, days[41].day, days[41].month];
            const monday = Calendar.monthDays(2026, 11, 1, null);
            r.monday = [monday[0].day, monday[1].day, monday[1].inMonth, monday[34].day];
            r.shift = [Calendar.shiftMonth(2026, 11, 1), Calendar.shiftMonth(2026, 0, -1),
                       Calendar.shiftMonth(2026, 5, -18)];
            r.order = [Calendar.weekOrder(0), Calendar.weekOrder(1)];
            r.visibleDays = [Calendar.visibleDays(days).length, Calendar.visibleDays(monday).length];
            r.titleCase = [Calendar.titleCase("17 de dezembro de 2026"), Calendar.titleCase("qui., 17 de dez."),
                           Calendar.titleCase("December 17, 2026")];
            r.calendar = [find(calendar, "monthTitle").text, find(find(calendar, "day18"), "label").text,
                          find(calendar, "weekday0").text,
                          find(find(calendar, "day0"), "label").visible, find(find(calendar, "day25"), "mark").visible,
                          find(find(calendar, "day18"), "mark").visible, calendar.days.length];
            calendar.show(1);
            r.calendarNext = [find(calendar, "monthTitle").text, calendar.days.length,
                              find(find(calendar, "day5"), "label").text];
            calendar.wheel(60); calendar.wheel(60);
            r.calendarWheel = find(calendar, "monthTitle").text;
            calendar.show(-14); calendar.goToday();
            r.calendarReset = find(calendar, "monthTitle").text;
            // Agenda: horas aceitas, lembretes do dia, os que vencem e a gravação.
            r.times = ["9", "10h", "930", "9:30", "09h30", "9.05", "24:00", "9:60", "x", ""].map(function (text) {
                const time = Agenda.parseTime(text);
                return time ? time.hours * 100 + time.minutes : null;
            });
            const saved = ["2026-12-17T15:00|B", "2026-12-17T09:30|A|com barra", "estragado", "2026-02-30T10:00|X",
                           "2026-12-01T08:00|Velho", "2026-12-18T07:00|C"];
            r.forDay = Agenda.forDay(saved, new Date(2026, 11, 17, 12)).map(function (e) {
                return e.time + " " + e.title;
            });
            r.marked = Object.keys(Agenda.marked(saved)).sort();
            r.due = Agenda.due(saved, new Date(2026, 11, 17, 9, 29), new Date(2026, 11, 17, 9, 30)).map(function (e) {
                return e.title;
            });
            const noon = new Date(2026, 11, 17, 12);
            const nine = new Date(2026, 11, 17, 9);
            const seven = new Date(2026, 11, 17, 7);
            r.add = [Agenda.add(saved, noon, "8", "  Café\\n da manhã ", seven),
                     Agenda.add(saved, noon, "25", "x", nine), Agenda.add(saved, noon, "8", "  ", nine)];
            r.remove = Agenda.remove(["a", "b", "a"], "a");
            // Horário que já passou não grava; o do minuto atual grava (e toca na hora).
            const lateClock = new Date(2026, 11, 17, 9, 30, 40);
            r.past = [Agenda.add(saved, noon, "9:29", "x", lateClock) === null,
                      Agenda.add(saved, noon, "9:30", "x", lateClock) !== null];
            // O do minuto atual, marcado depois do tique, toca já; um lembrete já gravado, não.
            const tick = new Date(2026, 11, 17, 9, 30, 0, 300);
            const titles = function (list) {
                return list.map(function (e) { return e.title; });
            };
            const now930 = Agenda.add(saved, noon, "9:30", "Agora", lateClock);
            const later931 = Agenda.add(saved, noon, "9:31", "Depois", lateClock);
            r.justDue = titles(Agenda.justDue(saved, now930, tick))
                .concat(titles(Agenda.justDue(saved, later931, tick)));
            // Com o Plasma fechado: os que venceram desde a última vez, até 7 dias atrás.
            r.missed = Agenda.missed(saved, new Date(2026, 10, 1), new Date(2026, 11, 17, 16)).map(function (e) {
                return e.title;
            });
            r.sameDay = [Agenda.sameDay(new Date(2026, 11, 17, 1), new Date(2026, 11, 17, 23)),
                         Agenda.sameDay(new Date(2026, 11, 16, 23), new Date(2026, 11, 17, 1))];
            // Popup do relógio: cabeçalho, agenda do dia, rodapé e a gravação de um lembrete.
            r.panel = [find(panel, "weekday").text, find(panel, "date").text, find(panel, "time").text,
                       find(panel, "place").text,
                       find(panel, "utc").text === "UTC " + panel.now.toISOString().slice(11, 16),
                       find(panel, "title").text, find(find(panel, "entry0"), "time").text,
                       find(find(panel, "entry1"), "label").text, find(panel, "empty").visible];
            panel.addReminder("25:00", "Nada");
            r.panelInvalid = find(panel, "timeField").invalid;
            panel.addReminder("10h", "Café");
            find(find(panel, "entry0"), "remove").children[1].clicked(null);
            panel.temperature = NaN; panel.place = "";
            r.panelEmpty = find(panel, "place").text;
            // Não perturbe: liga até bem no futuro e salva; desliga revogando o pedido dos apps.
            const at = new Date(2026, 11, 17, 9, 30);
            r.quietOn = Notices.toggleQuiet(fakeSettings, at);
            r.quietUntil = fakeSettings.notificationsInhibitedUntil.getFullYear();
            r.quietOff = Notices.toggleQuiet(fakeSettings, at);
            r.quietCleared = isNaN(fakeSettings.notificationsInhibitedUntil.getTime());
            r.quietCalls = fakeSettings.calls;
            r.quietSwitch = [find(history, "quiet").on];
            history.quiet = true;
            r.quietSwitch.push(find(history, "quiet").on);
            r.script = Tray.hideScript(["Cachy-Update", "mau'); x"]);
            r.noScript = Tray.hideScript(["mau'); x"]);
            // Avisos: texto puro, andamento de trabalho e o tempo de cada tipo.
            r.toasts = [find(find(toasts, "toast0"), "summary").text, find(find(toasts, "toast0"), "body").text,
                        find(find(toasts, "toast0"), "job").visible, find(find(toasts, "toast1"), "job").visible,
                        find(find(toasts, "toast1"), "body").visible];
            r.timeouts = [toasts.timeoutFor(-1, 1, 0, 0), toasts.timeoutFor(-1, 1, 0, 2), toasts.timeoutFor(0, 1, 0, 0),
                          toasts.timeoutFor(8000, 1, 0, 0), toasts.timeoutFor(-1, 2, 1, 0),
                          toasts.timeoutFor(-1, 2, 0, 0)];
            toasts.permanentJobs = false;
            r.timeouts.push(toasts.timeoutFor(-1, 2, 1, 0));
            find(toasts, "toast0").open();
            find(toasts, "toast1").open();
            r.log = log;
            console.log("RESULT " + JSON.stringify(r));
            Qt.quit();
        }
    }
}
"""


def run_harness(
    token_data: dict[str, Any], tmp_path: Path, source: str, extra_env: dict[str, str] | None = None
) -> dict[str, Any]:
    assert QML is not None
    root = write_plasmoids(token_data, tmp_path / "plasmoids")
    harness = tmp_path / "harness.qml"
    harness.write_text(source.replace("__ROOT__", root.as_uri()), encoding="utf-8")
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
    env.update(extra_env or {})
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    # Avisos e erros de QML dos widgets (o resultado em si pode citar o id deles).
    noise = [line for line in output.splitlines() if "RESULT " not in line and "org.graphiteblue" in line]
    assert noise == [], output
    result: dict[str, Any] = json.loads(lines[-1].split("RESULT ", 1)[1])
    return result


# A opção "volume acima de 100%" é a do sistema: grava RaiseMaximumVolume no plasmaparc.
SOUND_CONFIG_HARNESS = """
import QtQuick
import "__ROOT__/org.graphiteblue.controlcenter/contents/ui" as Cc

Item {
    Cc.SoundConfig { id: config }
    Timer {
        interval: 100; running: true
        onTriggered: {
            const r = [config.overAmplify];
            config.setOverAmplify(true);
            r.push(config.overAmplify);
            console.log("RESULT " + JSON.stringify(r));
            Qt.quit();
        }
    }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_sound_config_writes_the_system_option(token_data: dict[str, Any], tmp_path: Path) -> None:
    config = tmp_path / "config"
    result = run_harness(token_data, tmp_path, SOUND_CONFIG_HARNESS, {"XDG_CONFIG_HOME": str(config)})
    assert result == [False, True]
    assert (config / "plasmaparc").read_text(encoding="utf-8").split() == ["[General]", "RaiseMaximumVolume=true"]


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_app_icons_menu_and_notifications_logic(token_data: dict[str, Any], tmp_path: Path) -> None:
    result = run_harness(token_data, tmp_path, TRAY_HARNESS)
    assert result["split"] == [
        {"service": "org.kde.StatusNotifierItem-1-1", "path": "/StatusNotifierItem"},
        {"service": "", "path": ""},
    ]
    assert result["labels"] == ["Abrir", "Modo _escuro", "ab_c"]
    assert result["ids"] == [True, True, False, False, False]
    assert result["shown"] == [False, True, True, False]
    assert result["plain"] == [
        'a <b> "x" y',
        "",
        "Reunião <importante> 15h",
        "x<5 e y>3",
        "link",
        "Hoje, 10:00",
        "Atraso <i will be late>",
        "r",
        "a b c d",
    ]
    assert result["hugePlain"] == [True, True]
    assert result["icons"] == ["dialog-information", "/usr/share/x.png", "file:///tmp/x.png", "f", "f"]
    assert result["visible"] == ["Ativo", "Atencao", "matiz:clipboard"]
    assert result["attention"] is True
    assert result["chevron"] == [False, True, True]
    assert result["dragData"] == [True, "Ativo"]
    assert result["targets"] == [
        {"place": "bar", "index": 0},
        {"place": "bar", "index": 2},
        {"place": "tray", "index": 64},
        {"place": "bar", "index": 3},
        {"place": "bar", "index": 0},
    ]
    assert result["keyFor"] == ["Cachy-Update", "sni:A__o_1", "", "sni:matiz:clipboard"]
    assert result["menuPath"] == ["/MenuBar", "", "", ""]
    assert result["protoArrange"] == {"bar": ["constructor"], "tray": ["__proto__"]}
    assert result["sync"] == [["c", "a", "d"], 3]
    assert result["stable"] == [True, True, True, True]
    assert result["slot"] == [False, False, False, True, 28, "", False, 28]
    assert result["overflow"] == [3, True, True, False]
    # Nunca arrastados: ativos na barra; passivos e itens do Matiz dentro da bandeja. Id estranho e
    # repetido ficam de fora; a escolha guardada vale, e a bandeja ganha da barra.
    assert result["arrange"] == [
        {"bar": ["A", "B"], "tray": ["P", "matiz:clipboard"]},
        {"bar": ["B"], "tray": ["A", "P", "matiz:clipboard"]},
    ]
    assert result["keyIndex"] == [2, 2, 0, 2]
    assert result["iconStart"] == [3, 1, 2, 2]
    assert result["move"] == [
        {"bar": ["matiz:clipboard", "B", "Fechado"], "tray": ["A"]},
        {"tray": ["A", "B", "P", "matiz:clipboard"], "bar": ["Fechado"]},
        {"bar": ["B", "A", "Fechado"], "tray": []},
        {"tray": ["P", "A", "matiz:clipboard"], "bar": ["B", "Fechado"]},
        {"tray": ["P", "A", "matiz:clipboard"], "bar": ["B", "Fechado"]},
        {"tray": ["A", "P", "matiz:clipboard"], "bar": ["B", "Fechado"]},
    ]
    assert result["grid"] == [0, 1, 5, 0, 3]
    assert result["dropIndex"] == [2, 0, 0]
    # O texto copiado aparece como foi copiado (só os espaços se juntam), com marcas e tudo.
    assert result["clip"] == [2, "olá <b>mundo</b>", 1, 0]
    assert result["clipSearch"] == [1, 0, "Nada encontrado"]
    assert (result["back"], result["backInSub"]) == (False, [False, True])
    assert result["body"] == "a b c & d"
    assert result["ago"] == ["Agora", "Há 12 min", "09:05", ""]
    # Histórico: a contagem de novas, o ponto só nas novas, as ações em texto puro, marcar como lidas.
    assert result["newRule"] == [True, False, False, True, False, False]
    assert result["history"] == [
        "· 1 nova",
        True,
        False,
        "App · Há 2 min",
        False,
        True,
        "<b>Personalizar</b>",
        True,
        False,
        False,
    ]
    assert result["bell"] == [True, "bell", False, "bell-off"]
    assert result["days"] == [42, 29, False, 1, True, 1, 9, 0]
    assert result["monday"] == [30, 1, True, 3]
    assert result["visibleDays"] == [35, 35]
    assert result["titleCase"] == ["17 de Dezembro de 2026", "Qui, 17 de Dez", "December 17, 2026"]
    assert result["shift"] == [{"year": 2027, "month": 0}, {"year": 2025, "month": 11}, {"year": 2024, "month": 11}]
    assert result["order"] == [[0, 1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 0]]
    # Dezembro de 2026 em cinco semanas, sem os dias de novembro; o 24 tem lembrete.
    assert result["calendar"] == ["Dezembro 2026", "17", "D", False, True, False, 35]
    assert result["calendarNext"] == ["Janeiro 2027", 42, "1"]
    assert result["calendarWheel"] == "Dezembro 2026"
    assert result["calendarReset"] == "Dezembro 2026"
    assert result["times"] == [900, 1000, 930, 930, 930, 905, None, None, None, None]
    # Itens estragados (sem título, 30 de fevereiro) ficam de fora; o "|" do título é do título.
    assert result["forDay"] == ["09:30 A|com barra", "15:00 B"]
    assert result["marked"] == ["2026-12-01", "2026-12-17", "2026-12-18"]
    assert result["due"] == ["A|com barra"]
    # Gravar limpa o título e tira o que passou há mais de 7 dias; hora ou título vazios não gravam.
    assert result["add"] == [
        ["2026-12-17T08:00|Café da manhã", "2026-12-17T09:30|A|com barra", "2026-12-17T15:00|B", "2026-12-18T07:00|C"],
        None,
        None,
    ]
    assert result["remove"] == ["b", "a"]
    assert result["past"] == [True, True]
    assert result["justDue"] == ["Agora"]
    # "Velho" (dia 1º) passou de 7 dias: fica de fora, como na limpeza ao gravar.
    assert result["missed"] == ["A|com barra", "B"]
    assert result["sameDay"] == [True, False]
    assert result["panel"] == [
        "Quinta-feira",
        "17 de Dezembro de 2026",
        "09:30:15",
        "Rio <b>de</b> Janeiro · 27°C",
        True,
        "Agenda · 17 de Dez",
        "09:30",
        "Organizar <b>arquivos</b>",
        False,
    ]
    assert result["panelInvalid"] is True
    assert result["panelEmpty"] == ""
    assert (result["quietOn"], result["quietUntil"], result["quietOff"], result["quietCleared"]) == (
        True,
        2036,
        False,
        True,
    )
    assert result["quietCalls"] == ["save", "revoke", "save"]
    assert result["quietSwitch"] == [False, True]
    assert result["noScript"] == ""
    assert '["Cachy-Update"]' in result["script"] and "mau" not in result["script"]
    assert result["log"] == [
        ["press", "Atencao", 1, "Atencao"],
        ["press", "Atencao", 2, "Atencao"],
        ["overflow", "Outro", 1],
        ["chosen", "u1"],
        ["trigger", 1],
        ["submenu", 4, "Mais"],
        ["open", 0],
        ["action", 1, "settings"],
        ["readAll"],
        ["picked", 17, 11],
        [
            "reminders",
            [
                "2026-12-17T09:30|Revisão",
                "2026-12-17T10:00|Café",
                "2026-12-17T15:00|Organizar <b>arquivos</b>",
                "2026-12-18T08:00|Outro",
            ],
        ],
        ["reminders", ["2026-12-17T15:00|Organizar <b>arquivos</b>", "2026-12-18T08:00|Outro"]],
        ["toastOpened", 0],
        ["toastHidden", 1],
    ]
    assert result["toasts"] == ["Oi x", "a & b", False, True, False]
    assert result["timeouts"] == [5000, 10000, 0, 8000, 0, 5000, 5000]


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
@pytest.mark.parametrize(
    ("hidden", "shown", "expected"),
    [
        (None, None, ["Cachy-Update", "steam"]),
        (["org.kde.plasma.clipboard"], None, ["org.kde.plasma.clipboard", "Cachy-Update", "steam"]),
        ("org.kde.plasma.clipboard,steam", None, ["org.kde.plasma.clipboard", "steam", "Cachy-Update"]),
        (None, ["steam"], ["Cachy-Update"]),
    ],
)
def test_hide_script_hides_the_app_icons_in_the_tray_of_its_panel(
    token_data: dict[str, Any], tmp_path: Path, hidden: Any, shown: Any, expected: list[str]
) -> None:
    from tests.test_layout_script import DEFAULT_SETUP
    from tests.test_layout_script import run as run_layout

    script_harness = """
import QtQuick
import "__ROOT__/org.graphiteblue.appicons/contents/ui/Tray.js" as Tray
QtObject {
    Component.onCompleted: {
        console.log("RESULT " + JSON.stringify({ s: Tray.hideScript(["Cachy-Update", "steam", "x'); y"]) }));
        Qt.quit();
    }
}
"""
    script = run_harness(token_data, tmp_path, script_harness)["s"]
    # A bandeja com o widget e outra num painel sem ele (esta fica como está).
    setup = {
        **DEFAULT_SETUP,
        "panels": [["org.graphiteblue.appicons", "org.kde.plasma.systemtray"], ["org.kde.plasma.systemtray"]],
    }
    prelude = "panels()[0].widgets('org.kde.plasma.systemtray')[0].currentConfigGroup = ['General'];\n"
    if hidden is not None:
        prelude += (
            f"panels()[0].widgets('org.kde.plasma.systemtray')[0].writeConfig('hiddenItems', {json.dumps(hidden)});\n"
        )
    if shown is not None:
        prelude += (
            f"panels()[0].widgets('org.kde.plasma.systemtray')[0].writeConfig('shownItems', {json.dumps(shown)});\n"
        )
    result = run_layout(prelude + script, tmp_path, setup)
    with_widget, without = (panel["widgets"] for panel in result["panels"])
    tray = with_widget[1]
    assert tray["config"]["General/hiddenItems"] == expected
    assert tray["reloaded"] is True
    assert "General/hiddenItems" not in without[0]["config"] and without[0]["reloaded"] is False


# Texto de fora (nome de app, título de mídia, nome da rede) com HTML: os widgets o mostram como
# texto puro. No modo padrão, o Text do QML interpretaria o HTML e buscaria a imagem na rede.
HTML_HARNESS = r"""
import QtQuick
import "__ROOT__/org.graphiteblue.launcher/contents/ui" as Launcher
import "__ROOT__/org.graphiteblue.player/contents/ui" as Player
import "__ROOT__/org.graphiteblue.network/contents/ui" as Net
import "__ROOT__/org.graphiteblue.sound/contents/ui" as Snd
import "__ROOT__/org.graphiteblue.connection/contents/ui" as Con
import "__ROOT__/org.graphiteblue.controlcenter/contents/ui" as Cc
import "__ROOT__/org.graphiteblue.appicons/contents/ui" as Apps
import "__ROOT__/org.graphiteblue.topclock/contents/ui" as Top
import "__ROOT__/org.graphiteblue.notifications/contents/ui" as Bell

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
    ListModel { id: sinks }
    ListModel { id: nets }
    ListModel { id: screens }
    Snd.SoundView { width: 300; hasOutput: true; outputs: sinks }
    Con.ConnectionView { width: 300; status: bad; connections: nets }
    Cc.QuickSettingsView {
        width: 360; displays: screens; hasMedia: true; mediaTitle: bad; mediaArtist: bad
        hasNetwork: true; networkConnected: true; networkName: bad; hasBluetooth: true; bluetoothEnabled: true
        bluetoothConnected: 1; bluetoothName: bad
    }
    ListModel { id: notes }
    Bell.NotificationsView { width: 340; height: 300; notifications: notes }
    Top.ClockPanel { width: 330; place: bad; reminders: ["2026-12-17T09:30|" + bad]; today: new Date(2026, 11, 17, 12) }
    Apps.MenuView {
        width: 280; title: bad
        rows: [{ id: 1, label: bad, enabled: true, separator: false, toggle: "", checked: false, submenu: true }]
    }
    Component.onCompleted: {
        apps.append({ display: bad, description: bad, decoration: "" });
        sinks.append({ Name: "a", Description: bad });
        nets.append({ Name: bad, Section: bad, ConnectionState: 0, Type: 14 });
        screens.append({ displayName: "d", label: bad, brightness: 1, maxBrightness: 2 });
        screens.append({ displayName: "e", label: bad, brightness: 1, maxBrightness: 2 });
        notes.append({ summary: bad, body: bad, applicationName: bad, iconName: "", applicationIconName: "" });
    }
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


QT_QML_DIR = Path(QML).resolve().parent.parent / "qml" if QML else None


@pytest.mark.skipif(
    QT_QML_DIR is None or not (QT_QML_DIR / "QtQuick").is_dir(), reason="tipos do QtQuick (qmltypes) não encontrados"
)
def test_inline_components_do_not_shadow_qt_types() -> None:
    """Um `component Row` vira o Row do QtQuick no `as Row` (Qt 6.12): o cast dá nulo e o código
    segue sem erro. Foi o que deixou o nome da conexão e do aparelho Bluetooth vazios na barra."""
    assert QT_QML_DIR is not None
    files = [
        *QT_QML_DIR.glob("*.qmltypes"),
        *QT_QML_DIR.glob("QtQuick/**/*.qmltypes"),
        *QT_QML_DIR.glob("QtQml/**/*.qmltypes"),
    ]
    qt_types = {
        name for path in files for name in re.findall(r'"(?:QML|Qt[A-Za-z.]*)/([A-Z][A-Za-z0-9]*) ', path.read_text())
    }
    assert {"Row", "Item", "QtObject", "Timer"} <= qt_types
    roots = [SRC_DIR, SRC_DIR.parent / "editor", SRC_DIR.parent / "vitral"]
    sources = [path for root in roots for pattern in ("*.qml", "*.qml.in") for path in root.rglob(pattern)]
    clashes = [
        f"{path}: {name}"
        for path in sources
        for name in re.findall(r"^\s*component (\w+)\s*:", path.read_text(), re.MULTILINE)
        if name in qt_types
    ]
    assert clashes == []
