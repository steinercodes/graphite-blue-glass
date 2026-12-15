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

from gbg import build
from gbg.tokens import parse_tokens
from tests.conftest import SRC_DIR

WIDGETS = ("clock", "player", "system", "network", "places", "session", "workspaces", "topclock")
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
        used |= {name for pair in re.findall(r'\? "([a-z-]+)" : "([a-z-]+)"', text) for name in pair}
    assert used, "nenhum glifo encontrado: o padrão de busca está desatualizado"
    assert used <= defined, sorted(used - defined)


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

Item {
    Clock.ClockView { id: noon; now: new Date(2026, 11, 15, 12, 0, 0) }
    Clock.ClockView { id: midnight; now: new Date(2026, 11, 15, 0, 0, 0) }
    Sys.SystemView { id: system }
    Net.NetworkView { id: network }
    Net.Sparkline { id: spark; width: 100; height: 40; lineWidth: 2; values: [0, 5, 10] }
    Ws.WorkspacesView { id: last; count: 4; current: 3 }
    Ws.WorkspacesView { id: first; count: 4; current: 0 }
    Top.TopClockView { id: top }

    Component.onCompleted: {
        var result = {
            progress: [noon.dayProgress, midnight.dayProgress],
            titleCase: noon.titleCase("terça-feira, 15 de dezembro de 2026"),
            percent: [system.percent(NaN), system.percent(23.4), system.percent(99.6)],
            rate: [network.rate(NaN), network.rate(2048), network.rate(1572864)],
            spark: spark.points.map(function (p) { return [p.x, p.y]; }),
            neighbour: [last.neighbour(1), last.neighbour(-1), first.neighbour(-1), first.neighbour(1)],
            tidy: [top.tidy("ter., 15 de dez."), top.tidy("seg, 1 de jan")]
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
    assert result["tidy"] == ["Ter, 15 de Dez", "Seg, 1 de Jan"]
