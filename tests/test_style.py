"""Estilo Kvantum e ícones: arquivo gerado, componentes e `style apply`/`revert` com o KDE simulado."""

from __future__ import annotations

import configparser
import io
import re
from pathlib import Path
from typing import Any

import pytest

from matiz import build
from matiz.tokens import parse_tokens
from matiz_install import cli
from matiz_install.artifacts import component_of
from matiz_install.errors import InstallError
from matiz_install.installer import KVANTUM_TOOL, STYLE_KEYS
from matiz_install.state import load_state
from tests.conftest import SRC_DIR
from tests.test_installer import Harness

SELECTOR = "Kvantum/kvantum.kvconfig"
EXPECTED = {
    "glass": {
        ("kdeglobals", "KDE", "widgetStyle"): "kvantum",
        ("kdeglobals", "Icons", "Theme"): "GraphiteBlue",
        (SELECTOR, "General", "theme"): "GraphiteBlueGlass",
    },
}
EXPECTED["solid"] = {**EXPECTED["glass"], (SELECTOR, "General", "theme"): "GraphiteBlueSolid"}
# Antes do `style apply`: o usuário já usava o Kvantum com outro tema e tinha ícones escolhidos.
BEFORE_SELECTOR = "[General]\ntheme=KvArcDark\n\n[Applications]\nKvFlat=vlc\n"


def generated(token_data: dict[str, Any], mode: str) -> configparser.ConfigParser:
    plan = build.plan(parse_tokens(token_data), SRC_DIR)
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(plan.files[f"{mode}/installer/style.kconfig"].decode("utf-8"))
    return parser


def test_generated_file_names_the_theme_of_each_mode(token_data: dict[str, Any]) -> None:
    for mode in ("glass", "solid"):
        parser = generated(token_data, mode)
        assert {(f, g, k): parser.get(f"{f}:{g}", k) for f, g, k in STYLE_KEYS} == EXPECTED[mode]


def test_build_paths_belong_to_the_new_components(built: Path) -> None:
    kvantum = built / "glass/themes/GraphiteBlueGlass/Kvantum"
    assert {p.name for p in kvantum.iterdir()} == {"GraphiteBlueGlass.svg", "GraphiteBlueGlass.kvconfig"}
    found = component_of("themes/GraphiteBlueGlass/Kvantum/GraphiteBlueGlass.svg")
    assert found is not None and found.id == "kvantum"
    found = component_of("icons/GraphiteBlue/places/scalable/folder.svg")
    assert found is not None and found.id == "icons"
    found = component_of("icons/hicolor/scalable/apps/graphite-blue.svg")
    assert found is not None and found.id == "global-theme", "o ícone do lançador continua no tema global"
    assert component_of("installer/style.kconfig") is None


def values(h: Harness) -> dict[tuple[str, str, str], str | None]:
    return {(f, g, k): h.runner.value(f, g, k) for f, g, k in STYLE_KEYS}


@pytest.fixture
def installed(user_env: dict[str, str], built: Path) -> Harness:
    h = Harness(user_env, built)
    h.runner.tools.add(KVANTUM_TOOL)
    assert h.installer.install("glass") == 0
    (h.roots.config / "Kvantum").mkdir()
    (h.roots.config / SELECTOR).write_text(BEFORE_SELECTOR, encoding="utf-8")
    h.out.truncate(0)
    return h


def test_install_puts_the_kvantum_theme_where_kvantum_looks(installed: Harness) -> None:
    h = installed
    for mode in ("Glass", "Solid"):
        folder = h.data(f"themes/GraphiteBlue{mode}/Kvantum")
        assert (folder / f"GraphiteBlue{mode}.kvconfig").is_file() and (folder / f"GraphiteBlue{mode}.svg").is_file()
    assert h.data("icons/GraphiteBlue/index.theme").is_file()
    assert h.data("icons/GraphiteBlue/places/16/user-trash.svg").is_file()


def test_apply_writes_the_keys_and_keeps_the_rest_of_the_selector(installed: Harness) -> None:
    h = installed
    assert h.installer.settings_apply("style") == 0
    assert values(h) == EXPECTED["glass"]
    assert h.runner.value(SELECTOR, "Applications", "KvFlat") == "vlc"
    assert h.runner.value("kdeglobals", "General", "ColorScheme") is not None, "o esquema de cores continua"


def test_changing_mode_switches_the_kvantum_theme_only_when_applied(installed: Harness) -> None:
    h = installed
    assert h.installer.install("solid") == 0
    assert h.runner.value(SELECTOR, "General", "theme") == "KvArcDark", "sem `style apply`, o seletor é do usuário"
    assert h.installer.install("glass") == 0
    h.installer.settings_apply("style")
    assert h.installer.install("solid") == 0
    assert values(h) == EXPECTED["solid"]
    assert h.installer.settings_revert("style") == 0
    assert h.runner.value(SELECTOR, "General", "theme") == "KvArcDark"
    assert h.runner.value("kdeglobals", "KDE", "widgetStyle") is None
    assert h.runner.value("kdeglobals", "Icons", "Theme") is None


def test_uninstall_restores_the_style_before_removing_the_theme(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("style")
    assert h.installer.uninstall() == 0
    assert h.runner.value(SELECTOR, "General", "theme") == "KvArcDark"
    assert h.runner.value("kdeglobals", "KDE", "widgetStyle") is None
    assert not h.data("themes/GraphiteBlueGlass").exists()
    assert not h.data("icons/GraphiteBlue").exists()


def test_refused_without_kvantum(installed: Harness) -> None:
    h = installed
    h.runner.tools.discard(KVANTUM_TOOL)
    before = h.home()
    with pytest.raises(InstallError, match=f"precisa de {KVANTUM_TOOL} \\(pacote kvantum\\)"):
        h.installer.settings_apply("style")
    assert h.home() == before


def test_refused_without_the_components(user_env: dict[str, str], built: Path) -> None:
    h = Harness(user_env, built)
    h.runner.tools.add(KVANTUM_TOOL)
    assert h.installer.install("glass", ["color-scheme", "icons"]) == 0
    before = h.home()
    with pytest.raises(InstallError, match="precisa dos componentes kvantum") as error:
        h.installer.settings_apply("style")
    assert "--component color-scheme --component icons --component kvantum" in str(error.value)
    assert h.home() == before


def test_refused_when_xdg_data_home_is_not_where_kvantum_looks(user_env: dict[str, str], built: Path) -> None:
    env = {**user_env, "XDG_DATA_HOME": str(Path(user_env["HOME"]) / "dados")}
    h = Harness(env, built)
    h.runner.tools.add(KVANTUM_TOOL)
    assert h.installer.install("glass") == 0
    before = h.home()
    with pytest.raises(InstallError, match=r"o Kvantum só procura temas em .*/\.local/share/themes"):
        h.installer.settings_apply("style")
    assert h.home() == before
    state = load_state(h.roots)
    assert state is not None and state.style is None


def test_cli_style_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("style", "apply", "--yes") == 0, err.getvalue()
    assert "widgetStyle = kvantum" in out.getvalue()
    assert run("status") == 0
    assert "Estilo: Kvantum" in out.getvalue()
    assert run("style", "revert", "--yes") == 0, err.getvalue()
    assert h.runner.value(SELECTOR, "General", "theme") == "KvArcDark"


def test_an_interrupted_mode_switch_still_rewrites_the_kvantum_theme(installed: Harness) -> None:
    """O diário grava o modo novo antes dos passos; repetir a troca precisa regravar o tema do Kvantum."""
    h = installed
    h.installer.settings_apply("style")
    h.runner.failing.add("plasma-apply-colorscheme")
    with pytest.raises(InstallError):
        h.installer.install("solid")
    h.runner.failing.clear()
    assert h.installer.install("solid") == 0
    assert values(h) == EXPECTED["solid"]


def test_install_without_apply_then_mode_rewrites_the_kvantum_theme(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("style")
    assert h.installer.install("solid", apply=False) == 0
    assert h.installer.set_mode("solid") == 0
    assert values(h) == EXPECTED["solid"]


def test_a_symlinked_data_folder_is_where_kvantum_looks(user_env: dict[str, str], built: Path) -> None:
    """~/.local/share como link para outro disco é o mesmo lugar que o Kvantum procura: não há motivo para recusar."""
    share = Path(user_env["HOME"]) / ".local/share"
    elsewhere = Path(user_env["HOME"]).parent / "outro-disco"
    share.rename(elsewhere)
    share.symlink_to(elsewhere)
    h = Harness(user_env, built)
    h.runner.tools.add(KVANTUM_TOOL)
    assert h.installer.install("glass") == 0
    assert h.installer.settings_apply("style") == 0


def test_reinstalling_the_same_mode_with_the_style_applied_changes_nothing(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("style")
    h.out.seek(0)
    h.out.truncate(0)
    calls = len(h.runner.applied)
    assert h.installer.install("glass") == 0
    assert "Nada a fazer" in h.out.getvalue()
    assert len(h.runner.applied) == calls


def test_the_global_theme_does_not_choose_the_application_style(built: Path) -> None:
    """Escolher o tema global nas Configurações não pode desfazer o `style apply` (ADR 0012)."""
    for mode in ("Glass", "Solid"):
        defaults = (built / mode.lower() / f"plasma/look-and-feel/GraphiteBlue{mode}/contents/defaults").read_text(
            encoding="utf-8"
        )
        assert not re.search(r"^\s*widgetStyle\s*=", defaults, re.MULTILINE)
        assert "[kdeglobals][General]\nColorScheme=GraphiteBlue" in defaults
