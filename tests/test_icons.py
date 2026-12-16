"""Tema de ícones de pastas e lixeira: especificação, arquivos por tamanho e index.theme."""

from __future__ import annotations

import configparser
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from matiz import icons
from matiz.errors import ValidationError
from matiz.tokens import Tokens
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


BREEZE_NAMES = Path(__file__).parent / "data" / "breeze-6.33-names.txt"
# Pastas de aplicativos e de assuntos: no Breeze, a pasta com um emblema; aqui, como as pastas
# grandes do usuário, o contorno de pasta. Escolha de desenho (ADR 0012), não perda de sentido.
PLAIN_FOLDER_BY_DESIGN = frozenset(
    "folder-" + name
    for name in [
        "activities",
        "android",
        "appimage",
        "blender",
        "book",
        "bookmark",
        "build",
        "calculate",
        "chart",
        "cloud",
        "comic",
        "crash",
        "database",
        "deb",
        "design",
        "development",
        "docker",
        "drawing",
        "dropbox",
        "extension",
        "favorites",
        "flatpak",
        "games",
        "gdrive",
        "git",
        "godot",
        "html",
        "important",
        "java",
        "language",
        "library",
        "log",
        "mac",
        "mail",
        "notes",
        "onedrive",
        "owncloud",
        "paint",
        "podcast",
        "presentation",
        "print",
        "root",
        "rpm",
        "script",
        "sign",
        "snap",
        "stash",
        "sync",
        "table",
        "tar",
        "temp",
        "trash",
        "txt",
        "windows",
        "edit-sign-decrypted",
        "edit-sign-encrypt",
    ]
)
# Variantes que caem num nome nosso de mesmo sentido.
SAME_MEANING = {"folder-image-people": "folder-image"}
# Nomes cujo desenho do Breeze traz uma informação que o contorno de pasta perderia: a cor
# que o usuário escolheu no Dolphin, o estado de um cofre, a ação "nova pasta".
FOLDER_COLORS = [
    "folder-" + color
    for color in ["red", "orange", "yellow", "green", "cyan", "blue", "violet", "magenta", "brown", "grey", "black"]
]
MEANINGFUL = [
    *FOLDER_COLORS,
    *["folder-new", "folder-add", "folder-locked", "folder-unlocked", "folder-encrypted", "folder-decrypted"],
    "drive-harddisk-encrypted",
]


def resolve(name: str, ours: set[str]) -> str | None:
    """O nome que o KIconLoader acha neste tema: tira partes depois de hífen, ainda neste tema."""
    parts = name.split("-")
    for end in range(len(parts), 0, -1):
        candidate = "-".join(parts[:end])
        if candidate in ours:
            return candidate
    return None


def test_breeze_names_are_not_silently_replaced_by_a_generic_one(tokens: Tokens) -> None:
    """Todo nome do Breeze que este tema encobre está numa das listas acima, com motivo."""
    ours = {Path(p).stem for p in theme_files(tokens) if p.endswith(".svg")}
    lines = BREEZE_NAMES.read_text(encoding="utf-8").splitlines()
    breeze = [line for line in lines if line and not line.startswith("#")]
    assert len(breeze) > 100
    replaced = {name: found for name in breeze if (found := resolve(name, ours)) not in (None, name)}
    unexplained = {
        name: found
        for name, found in replaced.items()
        if name not in PLAIN_FOLDER_BY_DESIGN and SAME_MEANING.get(name) != found
    }
    assert unexplained == {}
    assert all(resolve(name, ours) == "folder" for name in PLAIN_FOLDER_BY_DESIGN)
    assert set(MEANINGFUL) <= set(breeze)
    assert set(MEANINGFUL) <= ours


def test_folder_colors_and_states_are_drawn_apart(tokens: Tokens) -> None:
    """Cada cor de pasta tem a sua cor; cofre fechado, aberto e "nova pasta" diferem da pasta."""
    files = theme_files(tokens)

    def strokes(name: str, size: str = "scalable") -> set[str]:
        return set(re.findall(r'stroke="([^"]+)"', files[f"{BASE}/places/{size}/{name}.svg"]))

    assert len({frozenset(strokes(name)) for name in FOLDER_COLORS}) == len(FOLDER_COLORS)
    assert strokes("folder-cyan") == strokes("folder")
    plain = files[f"{BASE}/places/scalable/folder.svg"]
    drawings = {
        files[f"{BASE}/places/{size}/{name}.svg"]
        for name in ("folder-new", "folder-locked", "folder-unlocked")
        for size in ("16", "scalable")
    }
    assert plain not in drawings
    assert len(drawings) == 6
    assert files[f"{BASE}/places/22/folder-locked.svg"] == files[f"{BASE}/places/22/folder-encrypted.svg"]
    assert files[f"{BASE}/places/22/drive-harddisk-encrypted.svg"] != files[f"{BASE}/places/22/drive-harddisk.svg"]
