"""Ajustes do Dolphin: tokens, arquivo gerado e `dolphin apply`/`revert` com o KDE simulado."""

from __future__ import annotations

import configparser
import io
import json
import re
from pathlib import Path
from typing import Any

import pytest

from matiz import build
from matiz.errors import ValidationError
from matiz.tokens import parse_tokens
from matiz_install import cli
from matiz_install.errors import InstallError
from matiz_install.installer import DOLPHIN_KEYS
from matiz_install.kde import Kde
from matiz_install.state import STATE_FILE, load_state
from tests.conftest import SRC_DIR
from tests.fakes import read_ini
from tests.test_installer import Harness

KCFG = Path("/usr/share/config.kcfg")
TOOLBAR = "MainWindow][Toolbar mainToolBar"
EXPECTED = {
    ("dolphinrc", "General", "ShowStatusBar"): "FullWidth",
    ("dolphinrc", "IconsMode", "MaximumTextLines"): "2",
    ("dolphinrc", "IconsMode", "IconSize"): "48",
    ("dolphinrc", "IconsMode", "PreviewSize"): "48",
    ("dolphinrc", TOOLBAR, "ToolButtonStyle"): "IconOnly",
}
# Configuração do usuário antes do `dolphin apply`: uma chave do tema já definida, outras alheias.
BEFORE = "[General]\nShowStatusBar=Small\nVersion=202\n\n[MainWindow]\nMenuBar=Disabled\n"


def generated(token_data: dict[str, Any], mode: str = "glass") -> configparser.ConfigParser:
    plan = build.plan(parse_tokens(token_data), SRC_DIR)
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(plan.files[f"{mode}/installer/dolphin.kconfig"].decode("utf-8"))
    return parser


def test_generated_file_has_every_key_from_the_tokens(token_data: dict[str, Any]) -> None:
    for mode in ("glass", "solid"):
        parser = generated(token_data, mode)
        assert {(f, g, k): parser.get(f"{f}:{g}", k) for f, g, k in DOLPHIN_KEYS} == EXPECTED
    token_data["dolphin"].update(toolbar_style="TextUnderIcon", status_bar="Disabled", label_lines=4, icon_size=32)
    parser = generated(token_data)
    assert parser.get(f"dolphinrc:{TOOLBAR}", "ToolButtonStyle") == "TextUnderIcon"
    assert parser.get("dolphinrc:General", "ShowStatusBar") == "Disabled"
    assert parser.get("dolphinrc:IconsMode", "MaximumTextLines") == "4"
    assert parser.get("dolphinrc:IconsMode", "IconSize") == parser.get("dolphinrc:IconsMode", "PreviewSize") == "32"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("toolbar_style", "icononly"),
        ("status_bar", "Hidden"),
        ("label_lines", 0),
        ("label_lines", 6),
        ("icon_size", 8),
        ("icon_size", 300),
    ],
)
def test_unknown_values_are_refused(token_data: dict[str, Any], key: str, value: object) -> None:
    token_data["dolphin"][key] = value
    with pytest.raises(ValidationError, match=f"dolphin.{key}"):
        parse_tokens(token_data)


@pytest.mark.skipif(not (KCFG / "dolphin_generalsettings.kcfg").is_file(), reason="Dolphin não instalado")
def test_keys_and_choices_exist_in_the_installed_dolphin(token_data: dict[str, Any]) -> None:
    """Chaves e opções dos tokens são as do Dolphin instalado (verificado no 26.12.0)."""
    general = (KCFG / "dolphin_generalsettings.kcfg").read_text(encoding="utf-8")
    icons = (KCFG / "dolphin_iconsmodesettings.kcfg").read_text(encoding="utf-8")
    status = re.search(r'<entry name="ShowStatusBar".*?</entry>', general, re.S)
    assert status is not None
    assert f'<choice name="{token_data["dolphin"]["status_bar"]}"' in status.group(0)
    assert '<group name="IconsMode">' in icons and '<entry name="MaximumTextLines"' in icons
    assert '<entry name="IconSize"' in icons and '<entry name="PreviewSize"' in icons


def test_kde_passes_one_group_option_per_nesting_level() -> None:
    calls: list[list[str]] = []

    class Runner:
        def run(self, args: list[str]) -> Any:
            calls.append(list(args))
            return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

        def which(self, name: str) -> str | None:
            return name

    Kde(Runner()).write("dolphinrc", TOOLBAR, "ToolButtonStyle", "IconOnly")  # type: ignore[arg-type]
    args = calls[0]
    assert args[args.index("--file") : args.index("--key")] == [
        "--file",
        "dolphinrc",
        "--group",
        "MainWindow",
        "--group",
        "Toolbar mainToolBar",
    ]


def config(h: Harness) -> dict[str, dict[str, str]]:
    path = h.roots.config / "dolphinrc"
    return read_ini(path) if path.exists() else {}


@pytest.fixture
def installed(user_env: dict[str, str], built: Path) -> Harness:
    h = Harness(user_env, built)
    assert h.installer.install("glass") == 0
    (h.roots.config / "dolphinrc").write_text(BEFORE, encoding="utf-8")
    h.out.truncate(0)
    return h


def test_apply_writes_nested_groups_and_leaves_other_keys(installed: Harness) -> None:
    h = installed
    assert h.installer.settings_apply("dolphin") == 0
    for (_, group, key), value in EXPECTED.items():
        assert config(h)[group][key] == value, (group, key)
    text = (h.roots.config / "dolphinrc").read_text(encoding="utf-8")
    assert "[MainWindow][Toolbar mainToolBar]\nToolButtonStyle=IconOnly" in text
    assert config(h)["MainWindow"] == {"MenuBar": "Disabled"}
    assert config(h)["General"]["Version"] == "202"
    assert h.runner.kwin_reconfigured == 0, "o Dolphin relê ao abrir; o KWin não precisa"


def test_revert_restores_values_and_removes_added_keys(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("dolphin")
    h.installer.settings_apply("dolphin")  # a segunda vez não troca o ponto de retorno
    assert h.installer.settings_revert("dolphin") == 0
    after = config(h)
    assert after["General"] == {"ShowStatusBar": "Small", "Version": "202"}
    assert not after.get("IconsMode") and not after.get(TOOLBAR)
    assert after["MainWindow"] == {"MenuBar": "Disabled"}
    state = load_state(h.roots)
    assert state is not None and state.dolphin is None
    with pytest.raises(InstallError, match="nada a desfazer"):
        h.installer.settings_revert("dolphin")


def test_reinstalling_and_uninstalling_keep_the_return_point(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("dolphin")
    h.installer.settings_apply("decoration")
    assert h.installer.install("solid") == 0
    state = load_state(h.roots)
    assert state is not None and state.dolphin is not None and state.decoration is not None
    assert h.installer.uninstall() == 0
    assert config(h)["General"]["ShowStatusBar"] == "Small"
    assert not config(h).get(TOOLBAR)
    state = load_state(h.roots)
    assert state is None or (state.dolphin is None and state.decoration is None)


def test_dry_run_and_cancel_change_nothing(installed: Harness) -> None:
    h = installed
    before = h.home()
    assert h.installer.settings_apply("dolphin", dry_run=True) == 0
    h.answers = [False]
    assert h.installer.settings_apply("dolphin") == 1
    assert h.home() == before


def test_record_of_another_set_is_refused(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("dolphin")
    path = h.roots.state / STATE_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    data["dolphin"] = {"kwinrc/org.kde.kdecoration2/library": None}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InstallError, match="chave inesperada em `dolphin`"):
        h.installer.settings_revert("dolphin")
    assert config(h)[TOOLBAR]["ToolButtonStyle"] == "IconOnly"


def test_cli_dolphin_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("dolphin", "apply", "--yes") == 0, err.getvalue()
    assert "ToolButtonStyle = IconOnly" in out.getvalue()
    assert run("status") == 0
    assert "Dolphin: ajustes do tema" in out.getvalue()
    assert run("dolphin", "revert", "--yes") == 0, err.getvalue()
    assert config(h)["General"]["ShowStatusBar"] == "Small"
