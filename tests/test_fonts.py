"""Fontes de vendor/: cópia conferida no build e instalação pelo componente fonts."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest

from matiz import build
from matiz.errors import ValidationError
from matiz.tokens import Tokens
from matiz_install import cli
from matiz_install.artifacts import COMPONENT_IDS
from matiz_install.errors import InstallError
from matiz_install.state import STATE_FILE, load_state
from tests.conftest import REPO_ROOT, SRC_DIR
from tests.fakes import read_ini
from tests.test_installer import Harness

FONTS = (
    "InterVariable.ttf",
    "InterVariable-Italic.ttf",
    "JetBrainsMono-Variable.ttf",
    "JetBrainsMono-Variable-Italic.ttf",
)
LICENSES = ("Inter-OFL.txt", "JetBrainsMono-OFL.txt")


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    return Harness(user_env, built)


def test_fonts_are_copied_byte_for_byte_to_both_modes(tokens: Tokens) -> None:
    result = build.plan(tokens, SRC_DIR)
    for name in (*FONTS, *LICENSES):
        original = (REPO_ROOT / "vendor" / "fonts" / name).read_bytes()
        for mode in ("glass", "solid"):
            assert result.files[f"{mode}/fonts/GraphiteBlue/{name}"] == original


def test_fonts_are_truetype_and_licensed() -> None:
    for name in FONTS:
        assert (REPO_ROOT / "vendor" / "fonts" / name).read_bytes()[:4] == b"\x00\x01\x00\x00", name
    for name in LICENSES:
        assert "SIL Open Font License, Version 1.1" in (REPO_ROOT / "vendor" / "fonts" / name).read_text("utf-8")


def test_changed_font_stops_the_build(tokens: Tokens, src_copy: Path) -> None:
    font = src_copy.parent / "vendor" / "fonts" / "InterVariable.ttf"
    font.write_bytes(font.read_bytes()[:-1])
    with pytest.raises(ValidationError, match="difere do sha256 registrado"):
        build.plan(tokens, src_copy)


def test_missing_font_stops_the_build(tokens: Tokens, src_copy: Path) -> None:
    (src_copy.parent / "vendor" / "fonts" / "JetBrainsMono-Variable.ttf").unlink()
    with pytest.raises(ValidationError, match=r"arquivo inexistente vendor/fonts/JetBrainsMono-Variable\.ttf"):
        build.plan(tokens, src_copy)


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ('id = "x"\nsource = "../src/components.toml"\noutput = "fonts/x"\nsha256 = "{h}"\n', "caminho relativo"),
        ('id = "x"\nsource = "fonts/Inter-OFL.txt"\noutput = "/tmp/x"\nsha256 = "{h}"\n', "caminho relativo"),
        ('id = "x"\nsource = "fonts/Inter-OFL.txt"\noutput = "fonts/x"\nsha256 = "ABC"\n', "64 dígitos"),
        ('id = "x"\nsource = "fonts/Inter-OFL.txt"\noutput = "fonts/x"\n', "exatamente de id"),
    ],
)
def test_asset_entries_are_validated(tokens: Tokens, src_copy: Path, entry: str, message: str) -> None:
    digest = hashlib.sha256((REPO_ROOT / "vendor" / "fonts" / "Inter-OFL.txt").read_bytes()).hexdigest()
    components = src_copy / "components.toml"
    components.write_text(
        components.read_text(encoding="utf-8") + "\n[[asset]]\n" + entry.replace("{h}", digest), encoding="utf-8"
    )
    with pytest.raises(ValidationError, match=message):
        build.plan(tokens, src_copy)


def test_konsole_profile_and_tokens_use_the_bundled_fonts(tokens: Tokens) -> None:
    result = build.plan(tokens, SRC_DIR)
    profile = result.files["glass/konsole/GraphiteBlue.profile"].decode("utf-8")
    assert "Font=JetBrains Mono," in profile
    assert tokens.values["typography.ui_family"] == "Inter Variable"


def test_install_puts_fonts_in_the_user_folder_and_refreshes_the_cache(h: Harness) -> None:
    assert "fonts" in COMPONENT_IDS
    assert h.installer.install("glass") == 0
    folder = h.data("fonts/GraphiteBlue")
    assert sorted(path.name for path in folder.iterdir()) == sorted((*FONTS, *LICENSES))
    assert h.runner.font_caches == [str(folder)]
    assert h.installer.install("glass") == 0
    assert h.runner.font_caches == [str(folder)], "sem mudança nas fontes, o cache não é refeito"


def test_without_fc_cache_fonts_are_still_installed(h: Harness) -> None:
    h.runner.tools.discard("fc-cache")
    assert h.installer.install("glass") == 0
    assert h.data("fonts/GraphiteBlue/InterVariable.ttf").is_file()
    assert "fc-cache" not in h.out.getvalue()


def test_uninstall_removes_the_fonts(h: Harness) -> None:
    h.installer.install("glass")
    assert h.installer.uninstall() == 0
    assert not h.data("fonts").exists()


# --- Fontes globais (`fonts apply` / `fonts revert`) ----------------------------

GLOBAL_KEYS = [
    ("General", "font"),
    ("General", "menuFont"),
    ("General", "toolBarFont"),
    ("General", "smallestReadableFont"),
    ("General", "fixed"),
    ("WM", "activeFont"),
]


def kdeglobals(h: Harness) -> dict[str, dict[str, str]]:
    return read_ini(h.roots.config / "kdeglobals")


@pytest.fixture
def installed(h: Harness) -> Harness:
    assert h.installer.install("glass") == 0
    path = h.roots.config / "kdeglobals"
    path.write_text(
        path.read_text(encoding="utf-8") + "\n[WM]\nactiveFont=Noto Sans,11,-1,5,700,0,0,0,0,0,0,0,0,0,0,1\n"
    )
    h.out.truncate(0)
    return h


def test_apply_writes_every_font_key_and_notifies(installed: Harness) -> None:
    h = installed
    assert h.installer.fonts_apply() == 0
    ini = kdeglobals(h)
    for group, key in GLOBAL_KEYS:
        family = "JetBrains Mono" if key == "fixed" else "Inter Variable"
        assert ini[group][key].startswith(f"{family},"), (group, key)
    assert ini["General"]["smallestReadableFont"].split(",")[1] == "8"
    assert ini["WM"]["activeFont"].split(",")[4] == "500"
    assert ini["General"]["ColorScheme"] == "GraphiteBlueGlass", "outras chaves ficam como estão"
    assert h.runner.signals == [
        ["/KDEPlatformTheme", "org.kde.KDEPlatformTheme.refreshFonts"],
        ["/KGlobalSettings", "org.kde.KGlobalSettings.notifyChange", "int32:1", "int32:0"],
    ]
    assert h.runner.kwin_reconfigured == 1


def test_revert_restores_values_and_removes_added_keys(installed: Harness) -> None:
    h = installed
    h.installer.fonts_apply()
    h.installer.fonts_apply()
    assert h.installer.fonts_revert() == 0
    ini = kdeglobals(h)
    assert ini["WM"]["activeFont"] == "Noto Sans,11,-1,5,700,0,0,0,0,0,0,0,0,0,0,1"
    assert not {"font", "menuFont", "toolBarFont", "smallestReadableFont", "fixed"} & set(ini["General"])
    state = load_state(h.roots)
    assert state is not None and state.fonts is None
    with pytest.raises(InstallError, match="nada a desfazer"):
        h.installer.fonts_revert()


def test_reinstalling_keeps_the_previous_fonts(installed: Harness) -> None:
    h = installed
    h.installer.fonts_apply()
    assert h.installer.install("solid") == 0
    state = load_state(h.roots)
    assert state is not None and state.fonts is not None
    assert h.installer.fonts_revert() == 0
    assert kdeglobals(h)["WM"]["activeFont"].startswith("Noto Sans,11")


def test_uninstall_restores_the_fonts(installed: Harness) -> None:
    h = installed
    h.installer.fonts_apply()
    assert h.installer.uninstall() == 0
    ini = kdeglobals(h)
    assert ini["WM"]["activeFont"].startswith("Noto Sans,11")
    assert "font" not in ini["General"]


def test_dry_run_and_cancel_change_nothing(installed: Harness) -> None:
    h = installed
    before = h.home()
    assert h.installer.fonts_apply(dry_run=True) == 0
    h.answers = [False]
    assert h.installer.fonts_apply() == 1
    assert h.home() == before
    assert h.runner.signals == []


def test_requires_the_fonts_component(h: Harness) -> None:
    h.installer.install("glass", ["color-scheme", "plasma-theme", "konsole"])
    with pytest.raises(InstallError, match="--component fonts"):
        h.installer.fonts_apply()
    assert "font" not in kdeglobals(h)["General"]


def test_refuses_when_installed_font_was_removed(installed: Harness) -> None:
    h = installed
    h.data("fonts/GraphiteBlue/InterVariable.ttf").unlink()
    with pytest.raises(InstallError, match="ausente ou editado"):
        h.installer.fonts_apply()
    assert "font" not in kdeglobals(h)["General"]


def test_without_dbus_tools_fonts_still_apply(installed: Harness) -> None:
    h = installed
    h.runner.tools -= {"dbus-send", "qdbus6"}
    assert h.installer.fonts_apply() == 0
    assert kdeglobals(h)["General"]["font"].startswith("Inter Variable,")


def test_tampered_record_is_refused(installed: Harness) -> None:
    h = installed
    h.installer.fonts_apply()
    path = h.roots.state / STATE_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    data["fonts"] = {"General/ColorScheme": "x"}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InstallError, match="chave de fonte inesperada"):
        h.installer.fonts_revert()
    assert kdeglobals(h)["General"]["ColorScheme"] == "GraphiteBlueGlass"


def test_cli_fonts_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("fonts", "apply", "--yes") == 0
    assert run("status") == 0
    assert "Fontes: Inter" in out.getvalue()
    assert run("fonts", "revert", "--yes") == 0
