"""Tema de ícones de pastas e lixeira, gerado a partir dos tokens (ADR 0012).

Segue a especificação de temas de ícones do freedesktop: `index.theme` lista as
pastas, e o tema herda o Breeze Dark em todo o resto. O Qt usa o tema que tem o
nome do ícone em qualquer tamanho, sem voltar ao herdado para os outros tamanhos;
por isso cada nome tem as três versões: grande (escalável) e pequenas (16 e 22).

Tudo em traço, como na referência 2 (ADR 0009): as pastas grandes são o contorno
de pasta na cor das pastas; os pequenos, o símbolo do tipo na cor do tipo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from matiz.errors import Issue, ValidationError
from matiz.fsutil import safe_relative
from matiz.i18n import _
from matiz.tokens import Tokens, read_toml

KINDS = ("folder", "symbol")
SMALL_SIZES = (16, 22)
_STYLE_COLORS = ("folder",)
_STYLE_STROKES = ("stroke", "large_stroke")
_ID = re.compile(r"[a-z][a-z0-9-]*")
_PATH = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]+")


@dataclass(frozen=True)
class Icon:
    names: tuple[str, ...]
    kind: str
    glyph: str
    tint: str


@dataclass(frozen=True)
class IconTheme:
    id: str
    output: str
    style: dict[str, str]
    strokes: dict[str, float]
    glyphs: dict[str, str]
    icons: tuple[Icon, ...]


def _number(value: object, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        return None
    return float(value)


def parse_glyphs(items: object, where: str, issues: list[Issue]) -> dict[str, str]:
    """Símbolos `[[glyph]]` (id e caminho SVG de 24 x 24). Também usados pelo Vitral (matiz/apptheme.py)."""
    glyphs: dict[str, str] = {}
    if not isinstance(items, list):
        issues.append(Issue(where, _("glyph deve ser uma lista de [[glyph]]")))
        return glyphs
    for number, item in enumerate(items):
        here = f"{where} glyph[{number}]"
        if not isinstance(item, dict) or set(item) != {"id", "path"}:
            issues.append(Issue(here, _("precisa exatamente de id e path")))
            continue
        glyph_id, path = item["id"], item["path"]
        if not isinstance(glyph_id, str) or not _ID.fullmatch(glyph_id) or glyph_id in glyphs:
            issues.append(Issue(here, _("id inválido ou repetido {id!r}").format(id=glyph_id)))
        elif not isinstance(path, str) or not _PATH.fullmatch(path):
            issues.append(Issue(here, _("path deve conter só comandos e números de caminho SVG")))
        else:
            glyphs[glyph_id] = path
    return glyphs


def load_icon_themes(src_dir: Path, entries: list[dict[str, object]], tokens: Tokens) -> list[IconTheme]:
    """Lê `[[icontheme]]` de components.toml e a especificação que cada um aponta."""
    issues: list[Issue] = []
    result: list[IconTheme] = []
    for index, entry in enumerate(entries):
        where = f"components.toml icontheme[{index}]"
        if set(entry) != {"id", "spec", "output"} or not all(isinstance(v, str) for v in entry.values()):
            issues.append(Issue(where, _("precisa exatamente de id, spec e output (texto)")))
            continue
        spec = f"src/{entry['spec']}"
        data = read_toml(src_dir / safe_relative(str(entry["spec"])))
        style_data = data.get("style")
        style: dict[str, str] = {}
        strokes: dict[str, float] = {}
        if not isinstance(style_data, dict):
            issues.append(Issue(spec, _("falta [style]")))
        else:
            for key in _STYLE_COLORS:
                ref = style_data.get(key)
                if not isinstance(ref, str) or ref not in tokens.colors:
                    issues.append(
                        Issue(f"{spec} style.{key}", _("token de cor inexistente {token!r}").format(token=ref))
                    )
                else:
                    style[key] = ref
            for key in _STYLE_STROKES:
                width = _number(style_data.get(key), 0.5, 4)
                if width is None:
                    issues.append(Issue(f"{spec} style.{key}", _("espessura de 0,5 a 4 obrigatória")))
                else:
                    strokes[key] = width
            extra = set(style_data) - set(_STYLE_COLORS) - set(_STYLE_STROKES)
            if extra:
                issues.append(
                    Issue(f"{spec} style", _("chaves desconhecidas: {keys}").format(keys=", ".join(sorted(extra))))
                )
        glyphs = parse_glyphs(data.get("glyph", []), spec, issues)
        icons: list[Icon] = []
        seen: set[str] = set()
        for number, item in enumerate(data.get("icon", [])):
            here = f"{spec} icon[{number}]"
            if not isinstance(item, dict) or set(item) != {"names", "kind", "glyph", "tint"}:
                issues.append(Issue(here, _("precisa exatamente de names, kind, glyph e tint")))
                continue
            names = item["names"]
            if (
                not isinstance(names, list)
                or not names
                or not all(isinstance(n, str) and _ID.fullmatch(n) for n in names)
            ):
                issues.append(Issue(here, _("names deve ser uma lista de nomes de ícone")))
                continue
            repeated = seen & set(names)
            if repeated:
                issues.append(Issue(here, _("nome repetido: {names}").format(names=", ".join(sorted(repeated)))))
            seen |= set(names)
            if item["kind"] not in KINDS:
                issues.append(Issue(here, _("kind deve ser um de {options}").format(options=", ".join(KINDS))))
            if item["glyph"] not in glyphs:
                issues.append(Issue(here, _("símbolo inexistente {glyph!r}").format(glyph=item["glyph"])))
            if item["tint"] not in tokens.colors:
                issues.append(Issue(here, _("token de cor inexistente {token!r}").format(token=item["tint"])))
            icons.append(Icon(tuple(names), str(item["kind"]), str(item["glyph"]), str(item["tint"])))
        unknown = set(data) - {"style", "glyph", "icon"}
        if unknown:
            issues.append(Issue(spec, _("tabelas desconhecidas: {tables}").format(tables=", ".join(sorted(unknown)))))
        if len(strokes) == len(_STYLE_STROKES) and "folder" in glyphs:
            result.append(IconTheme(str(entry["id"]), str(entry["output"]), style, strokes, glyphs, tuple(icons)))
        elif "folder" not in glyphs:
            issues.append(Issue(spec, _("falta o símbolo `folder`, usado nas pastas grandes")))
    if issues:
        raise ValidationError(issues)
    return result


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def _header(size: int) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!-- Gerado pelo Matiz a partir dos tokens do tema e de src/icons/. Não edite. -->\n"
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">\n'
    )


def _glyph(path: str, color: str, scale: float, stroke: float) -> str:
    """Símbolo do quadro de 24 x 24 em traço; `stroke` em px do quadro."""
    return (
        f'  <g transform="scale({_n(scale)})">\n'
        f'    <path d="{path}" fill="none" stroke="{color}" stroke-width="{_n(stroke)}" '
        'stroke-linecap="round" stroke-linejoin="round"/>\n  </g>\n'
    )


def _large_glyph(theme: IconTheme, icon: Icon, tokens: Tokens) -> tuple[str, str]:
    """Pastas grandes são o contorno de pasta na cor das pastas, como na referência 2."""
    if icon.kind == "folder":
        return theme.glyphs["folder"], tokens.colors[theme.style["folder"]].hex
    return theme.glyphs[icon.glyph], tokens.colors[icon.tint].hex


def render_large(theme: IconTheme, icon: Icon, tokens: Tokens) -> str:
    """Ícone de 64 x 64 (escalável), só em traço."""
    path, color = _large_glyph(theme, icon, tokens)
    return _header(64) + _glyph(path, color, 64 / 24, theme.strokes["large_stroke"]) + "</svg>\n"


def render_small(theme: IconTheme, icon: Icon, tokens: Tokens, size: int) -> str:
    """Símbolo do tipo em traço, na cor do tipo, como na barra lateral da referência 2."""
    color = tokens.colors[icon.tint].hex
    return _header(size) + _glyph(theme.glyphs[icon.glyph], color, size / 24, theme.strokes["stroke"]) + "</svg>\n"


def render_index(theme: IconTheme, tokens: Tokens) -> str:
    small = [f"places/{size}" for size in SMALL_SIZES]
    lines = [
        "# Gerado por matiz a partir de src/icons/places.toml. Não edite.",
        "[Icon Theme]",
        f"Name={tokens.values['meta.name']}",
        f"Comment=Pastas e lixeira do tema {tokens.values['meta.name']}; o resto vem do Breeze Dark",
        "Inherits=breeze-dark,hicolor",
        f"Directories={','.join([*small, 'places/scalable'])}",
        "",
    ]
    for size in SMALL_SIZES:
        lines += [f"[places/{size}]", f"Size={size}", "Context=Places", "Type=Fixed", ""]
    lines += ["[places/scalable]", "Size=64", "MinSize=32", "MaxSize=512", "Context=Places", "Type=Scalable", ""]
    return "\n".join(lines)


def render_icon_theme(theme: IconTheme, tokens: Tokens) -> dict[str, str]:
    """Arquivos do tema, relativos à saída do modo: index.theme e um SVG por nome e tamanho."""
    base = theme.output.format(id=tokens.id)
    files = {f"{base}/index.theme": render_index(theme, tokens)}
    for icon in theme.icons:
        large = render_large(theme, icon, tokens)
        smalls = {size: render_small(theme, icon, tokens, size) for size in SMALL_SIZES}
        for name in icon.names:
            files[f"{base}/places/scalable/{name}.svg"] = large
            for size, text in smalls.items():
                files[f"{base}/places/{size}/{name}.svg"] = text
    return files
