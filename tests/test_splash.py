"""Tela de abertura: QML gerado, carregamento real no ksplashqml e `splash apply`/`revert` com o KDE simulado."""

from __future__ import annotations

import configparser
import io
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
from matiz_install import cli
from matiz_install.artifacts import component_of
from matiz_install.errors import InstallError
from matiz_install.installer import SPLASH_KEYS, SPLASH_TOOL
from matiz_install.state import load_state, save_state
from tests.conftest import SRC_DIR
from tests.test_installer import Harness

KSPLASH = shutil.which(SPLASH_TOOL)
SPLASH = "plasma/look-and-feel/Obsidiana{mode}/contents/splash/Splash.qml"
EXPECTED = {
    mode: {("ksplashrc", "KSplash", "Engine"): "KSplashQML", ("ksplashrc", "KSplash", "Theme"): f"Obsidiana{title}"}
    for mode, title in (("glass", "Glass"), ("solid", "Solid"))
}
# Antes do `splash apply`: tela de abertura desligada, como no desktop de referência.
BEFORE = {("ksplashrc", "KSplash", "Engine"): "none", ("ksplashrc", "KSplash", "Theme"): "None"}


def plan_files(token_data: dict[str, Any]) -> dict[str, bytes]:
    return build.plan(parse_tokens(token_data), SRC_DIR).files


def test_generated_settings_name_the_global_theme_of_each_mode(token_data: dict[str, Any]) -> None:
    files = plan_files(token_data)
    for mode in ("glass", "solid"):
        parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
        parser.optionxform = str  # type: ignore[assignment,method-assign]
        parser.read_string(files[f"{mode}/installer/splash.kconfig"].decode("utf-8"))
        assert {(f, g, k): parser.get(f"{f}:{g}", k) for f, g, k in SPLASH_KEYS} == EXPECTED[mode]


def test_splash_belongs_to_the_global_theme_and_uses_the_palette(token_data: dict[str, Any]) -> None:
    files = plan_files(token_data)
    for mode in ("Glass", "Solid"):
        path = SPLASH.format(mode=mode)
        found = component_of(path)
        assert found is not None and found.id == "global-theme"
        qml = files[f"{mode.lower()}/{path}"].decode("utf-8")
        assert "{{" not in qml and "property int stage" in qml
        colors = set(re.findall(r'"(#[0-9A-Fa-f]{6})"', qml))
        palette = {value.upper() for value in token_data["palette"].values()}
        assert colors and {c.upper() for c in colors} <= palette, "só cores da paleta"
    token_data["palette"]["violet"] = "#FF8800"
    assert "#FF8800" in plan_files(token_data)[f"glass/{SPLASH.format(mode='Glass')}"].decode("utf-8").upper()


@pytest.mark.skipif(KSPLASH is None, reason=f"{SPLASH_TOOL} (plasma-workspace) não encontrado")
@pytest.mark.parametrize("mode", ["Glass", "Solid"])
def test_ksplashqml_loads_the_theme_by_name(built: Path, tmp_path: Path, mode: str) -> None:
    """O mesmo caminho do login: o ksplashqml acha o tema pelo nome nas pastas de dados e carrega o QML.

    Um tema que não existe cai no Breeze com código 0, por isso o teste exige ver o nosso arquivo
    no rastreamento das importações (e nenhum Splash.qml de outro tema).
    """
    assert KSPLASH is not None
    data = built / "obsidiana" / mode.lower()
    env = {
        **os.environ,
        "XDG_DATA_HOME": str(data),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
        "QML_IMPORT_TRACE": "1",
        "LC_ALL": "C.UTF-8",
    }
    done = subprocess.run(
        [KSPLASH, "--test", "--window", "--nofork", f"Obsidiana{mode}"],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        check=False,
    )
    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    loaded = set(re.findall(r"file://(\S+/Splash\.qml)", output))
    assert loaded == {str(data / SPLASH.format(mode=mode))}, output
    warnings = [line for line in output.splitlines() if "Splash.qml:" in line]
    assert not warnings, "\n".join(warnings)


QML = next((path for path in (shutil.which("qml6"), "/usr/lib/qt6/bin/qml") if path and Path(path).exists()), None)
QMLLINT_CANDIDATES = (shutil.which("qmllint6"), shutil.which("qmllint"), "/usr/lib/qt6/bin/qmllint")
QMLLINT = next((path for path in QMLLINT_CANDIDATES if path and Path(path).exists()), None)


@pytest.mark.skipif(QMLLINT is None, reason="qmllint (Qt 6) não encontrado")
@pytest.mark.parametrize("mode", ["Glass", "Solid"])
def test_qmllint_has_no_warnings(built: Path, mode: str) -> None:
    """Pega o que o QtQuick 6.12 aceita calado, como uma propriedade com nome errado (a cor vira branco)."""
    assert QMLLINT is not None
    splash = built / "obsidiana" / mode.lower() / SPLASH.format(mode=mode)
    done = subprocess.run(
        [QMLLINT, "--max-warnings", "0", splash.name],
        cwd=splash.parent,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr


# Carrega o Splash.qml gerado, passa pelas etapas e relata a fração da barra preenchida em cada uma.
HARNESS = """
import QtQuick
import QtQuick.Window

Window {
    width: 2560; height: 1080; visible: true
    property var results: []
    property var stages: [0, 1, 3, 6, 9]
    Loader { id: loader; anchors.fill: parent; source: "__SPLASH__" }
    function find(item, name) {
        if (item.objectName === name) return item
        for (let i = 0; i < item.children.length; ++i) {
            const found = find(item.children[i], name)
            if (found) return found
        }
        return null
    }
    Timer {
        interval: 700; repeat: true; running: loader.status === Loader.Ready
        property int index: -1
        onTriggered: {
            const bar = find(loader.item, "bar"), fill = find(loader.item, "progress")
            if (index >= 0) results.push(Math.round(fill.width / bar.width * 100) / 100)
            if (++index === stages.length) {
                console.log("RESULT " + JSON.stringify({ ratios: results, barWidth: bar.width }))
                Qt.quit()
                return
            }
            loader.item.stage = stages[index]
        }
    }
}
"""


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_progress_follows_the_login_stages_without_qml_warnings(built: Path, tmp_path: Path) -> None:
    """O ksplashqml cala os avisos de binding do QML; o `qml` do Qt os mostra, e eles reprovam."""
    assert QML is not None
    splash = built / "obsidiana" / "glass" / SPLASH.format(mode="Glass")
    harness = tmp_path / "splash.qml"
    harness.write_text(HARNESS.replace("__SPLASH__", splash.as_uri()), encoding="utf-8")
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    assert "Splash.qml" not in output, output
    result = json.loads(lines[-1].split("RESULT ", 1)[1])
    assert result["ratios"] == [0, 0.17, 0.5, 1, 1], "etapa 0 vazia, 6 completa, acima de 6 não passa do fim"
    assert result["barWidth"] == 240, "medidas da referência a 1080 px de altura"


def values(h: Harness) -> dict[tuple[str, str, str], str | None]:
    return {(f, g, k): h.runner.value(f, g, k) for f, g, k in SPLASH_KEYS}


@pytest.fixture
def installed(user_env: dict[str, str], built: Path) -> Harness:
    h = Harness(user_env, built)
    h.runner.tools.add(SPLASH_TOOL)
    assert h.installer.install("glass") == 0
    for (file, group, key), value in BEFORE.items():
        h.runner._set(file, group, key, value)
    h.out.truncate(0)
    return h


def test_apply_and_revert(installed: Harness) -> None:
    h = installed
    assert h.installer.settings_apply("splash") == 0
    assert values(h) == EXPECTED["glass"]
    assert h.installer.settings_revert("splash") == 0
    assert values(h) == BEFORE


def test_revert_removes_keys_that_did_not_exist(user_env: dict[str, str], built: Path) -> None:
    h = Harness(user_env, built)
    h.runner.tools.add(SPLASH_TOOL)
    assert h.installer.install("glass") == 0
    assert h.installer.settings_apply("splash") == 0
    assert h.installer.settings_revert("splash") == 0
    assert values(h) == dict.fromkeys(SPLASH_KEYS)


def test_changing_mode_switches_the_splash_only_when_applied(installed: Harness) -> None:
    h = installed
    assert h.installer.install("solid") == 0
    assert values(h) == BEFORE, "sem `splash apply`, a tela de abertura é do usuário"
    assert h.installer.settings_apply("splash") == 0
    assert h.installer.install("glass") == 0
    assert values(h) == EXPECTED["glass"]
    state = load_state(h.roots)
    assert state is not None and state.splash is not None, "a troca de modo mantém o ponto de retorno"
    assert h.installer.settings_revert("splash") == 0
    assert values(h) == BEFORE


def test_no_apply_mode_change_warns_about_the_splash_left_behind(installed: Harness) -> None:
    """--no-apply não grava na sessão, mas a tela de abertura apontaria para o pacote que sai: avisa."""
    h = installed
    assert h.installer.settings_apply("splash") == 0
    h.out.truncate(0)
    h.out.seek(0)
    assert h.installer.install("solid", apply=False) == 0
    assert values(h) == EXPECTED["glass"], "nada gravado na sessão"
    out = h.out.getvalue()
    assert "Atenção: estas chaves continuam no modo anterior" in out
    assert "ksplashrc [KSplash] Theme = ObsidianaSolid" in out
    assert h.installer.install("solid") == 0
    assert values(h) == EXPECTED["solid"]


def test_uninstall_restores_the_previous_splash(installed: Harness) -> None:
    h = installed
    assert h.installer.settings_apply("splash") == 0
    assert h.installer.uninstall() == 0
    assert values(h) == BEFORE
    assert not h.data("plasma/look-and-feel/ObsidianaGlass").exists()


def test_refused_without_ksplashqml(installed: Harness) -> None:
    h = installed
    h.runner.tools.discard(SPLASH_TOOL)
    before = h.home()
    with pytest.raises(InstallError, match=f"precisa de {SPLASH_TOOL} \\(pacote plasma-workspace\\)"):
        h.installer.settings_apply("splash")
    assert h.home() == before


def test_refused_without_the_global_theme(user_env: dict[str, str], built: Path) -> None:
    h = Harness(user_env, built)
    h.runner.tools.add(SPLASH_TOOL)
    assert h.installer.install("glass", ["color-scheme"]) == 0
    before = h.home()
    with pytest.raises(InstallError, match="precisa dos componentes global-theme"):
        h.installer.settings_apply("splash")
    assert h.home() == before
    state = load_state(h.roots)
    assert state is not None and state.splash is None


@pytest.mark.parametrize("damage", ["registro antigo", "editado"])
def test_refused_without_the_installed_splash(installed: Harness, damage: str) -> None:
    """Quem atualizou o repositório sem repetir `install` não tem o Splash.qml: o Plasma usaria o do Breeze."""
    h = installed
    path = "plasma/look-and-feel/ObsidianaGlass/contents/splash/Splash.qml"
    if damage == "registro antigo":
        state = load_state(h.roots)
        assert state is not None
        del state.files[path]
        save_state(h.roots, state)
        h.data(path).unlink()
    else:
        h.data(path).write_text("import QtQuick\nItem {}\n", encoding="utf-8")
    before = h.home()
    with pytest.raises(
        InstallError,
        match=r"ObsidianaGlass/contents/splash/Splash\.qml não está instalado ou foi editado; repita `install",
    ):
        h.installer.settings_apply("splash")
    assert h.home() == before


def test_cli_splash_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("splash", "apply", "--dry-run") == 0, err.getvalue()
    assert values(h) == BEFORE, "simulação não grava"
    assert run("splash", "apply", "--yes") == 0, err.getvalue()
    assert "Theme = ObsidianaGlass" in out.getvalue()
    assert run("status") == 0
    assert "Tela de abertura: a do tema" in out.getvalue()
    assert run("splash", "revert", "--yes") == 0, err.getvalue()
    assert values(h) == BEFORE
