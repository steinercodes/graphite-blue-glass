"""Tema do Vitral gerado dos tokens (`[[apptheme]]`, matiz/apptheme.py, ADR 0014)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from matiz import build
from matiz.apptheme import FORMAT, load_app_themes, render_app_theme
from matiz.errors import ValidationError
from matiz.tokens import Tokens
from tests.conftest import REPO_ROOT, SRC_DIR

ENTRY = {"id": "vitral-theme", "glyphs": ["icons/places.toml", "vitral/glyphs.toml"], "output": "vitral/theme.json"}


def theme_json(tokens: Tokens, mode: str) -> dict[str, object]:
    (theme,) = load_app_themes(SRC_DIR, [dict(ENTRY)])
    text = render_app_theme(theme, tokens, mode)["vitral/theme.json"]
    data: dict[str, object] = json.loads(text)
    return data


def test_values_come_from_the_tokens_of_each_mode(tokens: Tokens) -> None:
    glass, solid = theme_json(tokens, "glass"), theme_json(tokens, "solid")
    assert glass["format"] == FORMAT and glass["mode"] == "glass" and solid["mode"] == "solid"
    assert glass["blur"] is True and solid["blur"] is False
    assert glass["colors"]["color.tint.cyan"] == tokens.colors["color.tint.cyan"].hex  # type: ignore[index]
    assert glass["opacity"]["window"] < 1.0 and solid["opacity"]["window"] == 1.0  # type: ignore[index]
    assert glass["geometry"]["radius_window"] == tokens.namespace("glass")["geometry.radius_window"]  # type: ignore[index]
    assert glass["typography"]["ui_family"] == "Inter Variable"  # type: ignore[index]


def test_glyphs_merge_the_icon_theme_and_the_interface(tokens: Tokens) -> None:
    glyphs = theme_json(tokens, "glass")["glyphs"]
    assert {"folder", "home", "trash", "file", "code", "archive"} <= set(glyphs), "do tema de ícones"  # type: ignore[arg-type]
    assert {"back", "search", "grid", "list", "close", "restore"} <= set(glyphs), "da interface"  # type: ignore[arg-type]


def test_every_glyph_and_color_the_vitral_uses_exists(tokens: Tokens) -> None:
    """Símbolos e tokens citados no C++ e na QML do Vitral existem no tema gerado."""
    data = theme_json(tokens, "glass")
    used_glyphs: set[str] = set()
    used_colors: set[str] = set()
    for path in [*(REPO_ROOT / "vitral/qml").glob("*.qml"), *(REPO_ROOT / "vitral/src").glob("*.cpp")]:
        text = path.read_text(encoding="utf-8")
        used_glyphs |= set(re.findall(r'glyph: "([a-z-]+)"', text)) | set(re.findall(r'ui\.glyph\("([a-z-]+)"\)', text))
        if path.name == "text.cpp":  # tabela de tipos
            used_glyphs |= set(re.findall(r'\{"[a-z]+", "([a-z-]+)", "color\.', text))
        if path.name == "placesmodel.cpp":  # ícone do KDE -> símbolo
            pairs = r'QStringLiteral\("[a-z-]+"\), QStringLiteral\("([a-z-]+)"\)\}'
            used_glyphs |= set(re.findall(pairs, text))
        used_colors |= set(re.findall(r'"(color\.[a-z_]+\.[a-z_]+)"', text))
    assert len(used_glyphs) > 20 and len(used_colors) > 15, "a busca achou os usos"
    assert used_glyphs <= set(data["glyphs"]), sorted(used_glyphs - set(data["glyphs"]))  # type: ignore[arg-type]
    assert used_colors <= set(data["colors"]), sorted(used_colors - set(data["colors"]))  # type: ignore[arg-type]


def test_build_writes_one_theme_per_mode(tokens: Tokens) -> None:
    result = build.plan(tokens, SRC_DIR)
    for mode in ("glass", "solid"):
        data = json.loads(result.files[f"{mode}/vitral/theme.json"])
        assert data["mode"] == mode


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ({**ENTRY, "extra": 1}, "precisa exatamente"),
        ({**ENTRY, "glyphs": []}, "precisa exatamente"),
        ({**ENTRY, "glyphs": ["icons/places.toml", 3]}, "precisa exatamente"),
        ({**ENTRY, "output": 7}, "devem ser texto"),
    ],
)
def test_invalid_entries(entry: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load_app_themes(SRC_DIR, [entry])


def test_repeated_glyph_between_files_is_an_error(src_copy: Path) -> None:
    extra = src_copy / "vitral" / "glyphs.toml"
    extra.write_text(extra.read_text() + '\n[[glyph]]\nid = "folder"\npath = "M0,0 L1,1"\n', encoding="utf-8")
    with pytest.raises(ValidationError, match="já definido"):
        load_app_themes(src_copy, [dict(ENTRY)])


def test_invalid_glyph_path_is_an_error(src_copy: Path) -> None:
    extra = src_copy / "vitral" / "glyphs.toml"
    extra.write_text(extra.read_text() + '\n[[glyph]]\nid = "mau"\npath = "M0,0 <script>"\n', encoding="utf-8")
    with pytest.raises(ValidationError, match="caminho SVG"):
        load_app_themes(src_copy, [dict(ENTRY)])
