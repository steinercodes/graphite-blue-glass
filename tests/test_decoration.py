"""Decoração das janelas: tokens, arquivo gerado e `decoration apply`/`revert` com o KDE simulado."""

from __future__ import annotations

import configparser
import io
import json
from pathlib import Path
from typing import Any

import pytest

from matiz import build
from matiz.errors import ValidationError
from matiz.tokens import parse_tokens
from matiz_install import cli
from matiz_install.errors import InstallError
from matiz_install.installer import DECORATION_KEYS
from matiz_install.state import STATE_FILE, load_state
from tests.conftest import SRC_DIR
from tests.fakes import read_ini
from tests.test_installer import Harness

KCFG = Path("/usr/share/config.kcfg")
EXPECTED = {
    ("breezerc", "Windeco", "TitleAlignment"): "AlignLeft",
    ("breezerc", "Windeco", "ButtonSize"): "ButtonLarge",
    ("breezerc", "Common", "OutlineEnabled"): "true",
    ("kwinrc", "org.kde.kdecoration2", "library"): "org.kde.breeze",
    ("kwinrc", "org.kde.kdecoration2", "theme"): "Breeze",
    ("kwinrc", "org.kde.kdecoration2", "BorderSize"): "None",
    ("kwinrc", "org.kde.kdecoration2", "BorderSizeAuto"): "false",
}


def generated(token_data: dict[str, Any], mode: str = "glass") -> configparser.ConfigParser:
    plan = build.plan(parse_tokens(token_data), SRC_DIR)
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(plan.files[f"{mode}/installer/decoration.kconfig"].decode("utf-8"))
    return parser


def test_generated_file_has_every_key_from_the_tokens(token_data: dict[str, Any]) -> None:
    for mode in ("glass", "solid"):
        parser = generated(token_data, mode)
        values = {(f, g, k): parser.get(f"{f}:{g}", k) for f, g, k in DECORATION_KEYS}
        assert values == EXPECTED
    token_data["decoration"]["title_alignment"] = "AlignCenter"
    token_data["decoration"]["outline"] = False
    parser = generated(token_data)
    assert parser.get("breezerc:Windeco", "TitleAlignment") == "AlignCenter"
    assert parser.get("breezerc:Common", "OutlineEnabled") == "false"


@pytest.mark.parametrize(
    ("key", "value"),
    [("title_alignment", "left"), ("button_size", "Large"), ("border_size", "Oversized"), ("outline", "yes")],
)
def test_unknown_values_are_refused(token_data: dict[str, Any], key: str, value: str) -> None:
    token_data["decoration"][key] = value
    with pytest.raises(ValidationError, match=f"decoration.{key}"):
        parse_tokens(token_data)


@pytest.mark.skipif(not (KCFG / "breeze-decoration.kcfg").is_file(), reason="Breeze não instalado")
def test_token_choices_exist_in_the_installed_breeze(token_data: dict[str, Any]) -> None:
    """Os nomes dos tokens são os das opções do Breeze e do KWin instalados (verificado no 6.8.4)."""
    breeze = (KCFG / "breeze-decoration.kcfg").read_text(encoding="utf-8")
    kwin = (KCFG / "kwindecorationsettings.kcfg").read_text(encoding="utf-8")
    decoration = token_data["decoration"]
    assert f'<choice name="{decoration["title_alignment"]}"' in breeze
    assert f'<choice name="{decoration["button_size"]}"' in breeze
    assert '<group name="org.kde.kdecoration2">' in kwin
    for _, group, key in DECORATION_KEYS:
        assert f'name="{key}"' in breeze or f'key="{key}"' in kwin, (group, key)


def config(h: Harness, name: str) -> dict[str, dict[str, str]]:
    path = h.roots.config / name
    return read_ini(path) if path.exists() else {}


@pytest.fixture
def installed(h: Harness) -> Harness:
    assert h.installer.install("glass") == 0
    (h.roots.config / "kwinrc").write_text(
        "[org.kde.kdecoration2]\nButtonsOnLeft=MS\nBorderSize=Tiny\n\n[Plugins]\nblurEnabled=true\n", encoding="utf-8"
    )
    h.out.truncate(0)
    return h


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    return Harness(user_env, built)


def test_apply_writes_every_key_and_reconfigures_kwin(installed: Harness) -> None:
    h = installed
    assert h.installer.settings_apply("decoration") == 0
    for (file, group, key), value in EXPECTED.items():
        assert config(h, file)[group][key] == value, (file, group, key)
    kwinrc = config(h, "kwinrc")
    assert kwinrc["org.kde.kdecoration2"]["ButtonsOnLeft"] == "MS", "outras chaves ficam como estão"
    assert kwinrc["Plugins"] == {"blurEnabled": "true"}
    assert h.runner.kwin_reconfigured == 1


def test_revert_restores_values_and_removes_added_keys(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("decoration")
    h.installer.settings_apply("decoration")
    assert h.installer.settings_revert("decoration") == 0
    kwinrc = config(h, "kwinrc")["org.kde.kdecoration2"]
    assert kwinrc == {"ButtonsOnLeft": "MS", "BorderSize": "Tiny"}
    assert not any(config(h, "breezerc").values())
    state = load_state(h.roots)
    assert state is not None and state.decoration is None
    with pytest.raises(InstallError, match="nada a desfazer"):
        h.installer.settings_revert("decoration")


def test_reinstalling_and_uninstalling_keep_the_return_point(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("decoration")
    assert h.installer.install("solid") == 0
    state = load_state(h.roots)
    assert state is not None and state.decoration is not None
    assert h.installer.uninstall() == 0
    assert config(h, "kwinrc")["org.kde.kdecoration2"] == {"ButtonsOnLeft": "MS", "BorderSize": "Tiny"}


def test_dry_run_and_cancel_change_nothing(installed: Harness) -> None:
    h = installed
    before = h.home()
    assert h.installer.settings_apply("decoration", dry_run=True) == 0
    h.answers = [False]
    assert h.installer.settings_apply("decoration") == 1
    assert h.home() == before
    assert h.runner.kwin_reconfigured == 0


def test_without_qdbus_the_decoration_still_applies(installed: Harness) -> None:
    h = installed
    h.runner.tools -= {"qdbus6"}
    assert h.installer.settings_apply("decoration") == 0
    assert config(h, "breezerc")["Windeco"]["TitleAlignment"] == "AlignLeft"


def test_tampered_record_is_refused(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("decoration")
    path = h.roots.state / STATE_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    data["decoration"] = {"kdeglobals/General/ColorScheme": "x"}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InstallError, match="chave inesperada em `decoration`"):
        h.installer.settings_revert("decoration")
    assert config(h, "breezerc")["Windeco"]["TitleAlignment"] == "AlignLeft"


def test_cli_decoration_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("decoration", "apply", "--yes") == 0
    assert run("status") == 0
    assert "Decoração: Breeze do tema" in out.getvalue()
    assert run("decoration", "revert", "--yes") == 0, err.getvalue()
