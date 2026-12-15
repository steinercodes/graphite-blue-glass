"""Fontes de vendor/: cópia conferida no build e instalação pelo componente fonts."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from gbg import build
from gbg.errors import ValidationError
from gbg.tokens import Tokens
from gbg_install.artifacts import COMPONENT_IDS
from tests.conftest import REPO_ROOT, SRC_DIR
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
