"""Tema de ícones de pastas e lixeira: especificação, arquivos por tamanho e index.theme."""

from __future__ import annotations

import configparser
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from gbg import icons
from gbg.errors import ValidationError
from gbg.tokens import Tokens
from tests.conftest import SRC_DIR

ENTRY: dict[str, object] = {"id": "icon-theme", "spec": "icons/places.toml", "output": "icons/{id}"}
BASE = "icons/GraphiteBlue"
# Nomes que o Dolphin e o painel de locais pedem para as pastas do usuário (xdg-user-dirs).
USER_DIRS = (
    "user-home",
    "user-desktop",
    "folder-documents",
    "folder-download",
    "folder-pictures",
    "folder-music",
    "folder-videos",
    "folder-templates",
    "folder-publicshare",
    "user-trash",
    "user-trash-full",
    "folder",
)


def theme_files(tokens: Tokens, src: Path = SRC_DIR) -> dict[str, str]:
    (theme,) = icons.load_icon_themes(src, [ENTRY], tokens)
    return icons.render_icon_theme(theme, tokens)


def index(files: dict[str, str]) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=True)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(files[f"{BASE}/index.theme"])
    return parser


def test_every_name_has_every_size(tokens: Tokens) -> None:
    """O Qt não volta ao tema herdado para outro tamanho: um nome presente precisa de todos."""
    files = theme_files(tokens)
    directories = index(files)["Icon Theme"]["Directories"].split(",")
    assert directories == ["places/16", "places/22", "places/scalable"]
    names = {Path(p).stem for p in files if p.endswith(".svg")}
    assert set(USER_DIRS) <= names
    for name in names:
        for directory in directories:
            assert f"{BASE}/{directory}/{name}.svg" in files, (name, directory)


def test_index_declares_sizes_and_inherits_breeze_dark(tokens: Tokens) -> None:
    parser = index(theme_files(tokens))
    assert parser["Icon Theme"]["Inherits"] == "breeze-dark,hicolor"
    assert parser["Icon Theme"]["Name"] == "Graphite Blue"
    for size in (16, 22):
        assert parser[f"places/{size}"]["Size"] == str(size) and parser[f"places/{size}"]["Type"] == "Fixed"
    assert parser["places/scalable"]["Type"] == "Scalable"


def strokes(svg: str) -> set[str | None]:
    return {n.get("stroke") for n in ET.fromstring(svg).iter() if n.tag.endswith("path")}


def test_small_icons_use_the_color_of_their_type(tokens: Tokens) -> None:
    files = theme_files(tokens)
    for size in (16, 22):
        assert strokes(files[f"{BASE}/places/{size}/folder-documents.svg"]) == {tokens.colors["color.tint.orange"].hex}
        assert strokes(files[f"{BASE}/places/{size}/user-desktop.svg"]) == {tokens.colors["color.tint.violet"].hex}


def test_large_folders_are_the_same_outline_in_the_folder_color(tokens: Tokens) -> None:
    """Na referência 2, todas as pastas da área de arquivos são o mesmo contorno ciano."""
    files = theme_files(tokens)
    folder = files[f"{BASE}/places/scalable/folder.svg"]
    assert strokes(folder) == {tokens.colors["color.tint.cyan"].hex}
    assert files[f"{BASE}/places/scalable/folder-documents.svg"] == folder
    assert files[f"{BASE}/places/scalable/user-home.svg"] == folder
    assert all(n.get("fill") in (None, "none") for n in ET.fromstring(folder).iter() if n.tag.endswith("path"))
    trash = files[f"{BASE}/places/scalable/user-trash.svg"]
    assert trash != folder and strokes(trash) == {tokens.colors["color.text.secondary"].hex}


def test_tokens_drive_the_colors(tokens: Tokens, src_copy: Path) -> None:
    spec = src_copy / "icons/places.toml"
    text = spec.read_text(encoding="utf-8")
    text = text.replace('folder = "color.tint.cyan"', 'folder = "color.tint.yellow"', 1)
    text = text.replace('tint = "color.tint.orange"', 'tint = "color.tint.red"', 1)
    text = re.sub(r"^large_stroke = [0-9.]+", "large_stroke = 3.5", text, count=1, flags=re.M)
    text = re.sub(r"^stroke = [0-9.]+", "stroke = 0.75", text, count=1, flags=re.M)
    spec.write_text(text, encoding="utf-8")
    files = theme_files(tokens, src_copy)
    assert strokes(files[f"{BASE}/places/scalable/folder.svg"]) == {tokens.colors["color.tint.yellow"].hex}
    assert strokes(files[f"{BASE}/places/16/folder-documents.svg"]) == {tokens.colors["color.tint.red"].hex}

    def widths(path: str) -> set[str | None]:
        return {n.get("stroke-width") for n in ET.fromstring(files[path]).iter() if n.tag.endswith("path")}

    assert widths(f"{BASE}/places/scalable/folder.svg") == {"3.5"}
    assert widths(f"{BASE}/places/22/folder-documents.svg") == {"0.75"}


def test_output_is_valid_svg_with_no_external_references(tokens: Tokens) -> None:
    for path, text in theme_files(tokens).items():
        if path.endswith(".svg"):
            ET.fromstring(text)
            assert not re.search(r"(href|url\()\s*=?\s*['\"]?(https?:|file:|/)", text), path


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('glyph = "music"', 'glyph = "nao-existe"', "símbolo inexistente 'nao-existe'"),
        ('tint = "color.tint.red"', 'tint = "color.nao.existe"', "token de cor inexistente 'color.nao.existe'"),
        ('names = ["folder-templates"]', 'names = ["folder-music"]', "nome repetido: folder-music"),
        ('kind = "symbol"', 'kind = "lixo"', "kind deve ser um de"),
        ("stroke = 1.6", "stroke = 9.0", "style.stroke"),
        ('folder = "color.tint.cyan"', 'folder = "color.nao.existe"', "style.folder"),
        ("M4,6 H20 V18 H4 Z M10,9.5", "M4,6 H20 '/><script/> Z M10,9.5", "só comandos e números"),
    ],
)
def test_invalid_specs_are_refused(tokens: Tokens, src_copy: Path, old: str, new: str, message: str) -> None:
    spec = src_copy / "icons/places.toml"
    text = spec.read_text(encoding="utf-8")
    assert text.count(old) >= 1, old
    spec.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ValidationError, match=re.escape(message)):
        icons.load_icon_themes(src_copy, [ENTRY], tokens)
