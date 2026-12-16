"""Tema de cursores gerado a partir dos tokens (etapa 7).

Formato do Plasma 6: `cursors_scalable/<nome>/` com um SVG por quadro e um `metadata.json`
(ponto ativo, tamanho nominal e, nos animados, o tempo de cada quadro). O KWin desenha esses
SVGs no Wayland. Aplicativos X11 e GTK3 leem o formato XCursor, em `cursors/`, gerado a partir
dos SVGs pelo `kcursorgen` do Breeze (`render_xcursors`).

Cada cursor é desenhado em camadas: sombra, contorno de todas as formas, preenchimento por
cima, detalhes e selo. O contorno de todas as partes vem antes do preenchimento, então partes
que se tocam formam uma silhueta só. Formas `light` (as mãos, a lente da lupa) invertem as
cores: corpo claro e contorno escuro.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from matiz.errors import Issue, ValidationError
from matiz.fsutil import safe_relative
from matiz.i18n import _
from matiz.tokens import Tokens, read_toml

CANVAS = 32
NOMINAL = 24
CENTER = CANVAS / 2
BADGE_CENTER = (22.5, 23.0)
BADGE_RADIUS = 6.0
# Tamanhos dos arquivos XCursor, os mesmos do Breeze 6.8.4 (12 a 72 px).
XCURSOR_SIZES = (12, 18, 24, 30, 36, 42, 48, 54, 60, 66, 72)
KCURSORGEN = "kcursorgen"  # pacote breeze (Plasma 6)
XCURSORGEN = "xcursorgen"  # pacote xorg-xcursorgen; o kcursorgen o chama para montar cada arquivo

_COLORS = ("body", "outline", "accent", "danger", "shadow")
_NUMBERS = {
    "outline_width": (0.5, 6.0),
    "shadow_blur": (0.0, 4.0),
    "shadow_opacity": (0.0, 1.0),
    "frames": (2, 60),
    "frame_delay": (10, 500),
}
_NAME = re.compile(r"[A-Za-z0-9_-]+")
_ID = re.compile(r"[a-z][a-z0-9-]*")
_PATH = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]+")
_SHAPE_COLORS = ("body", "light", "accent", "danger")
_BADGE_COLORS = ("accent", "danger")
# Opacidade do trilho do giro de espera (a cor do contorno sobre o corpo).
_TRACK_OPACITY = 0.25


@dataclass(frozen=True)
class Shape:
    id: str
    fill: tuple[str, ...] = ()
    line: tuple[str, ...] = ()
    width: float = 2.0
    detail: str = ""
    color: str = "body"


@dataclass(frozen=True)
class Badge:
    id: str
    line: str
    color: str = "accent"


@dataclass(frozen=True)
class Cursor:
    name: str
    shapes: tuple[str, ...]
    hotspot: tuple[float, float]
    rotate: float = 0.0
    mirror: bool = False
    badge: str = ""
    spinner: str = ""


@dataclass(frozen=True)
class CursorTheme:
    id: str
    output: str
    colors: dict[str, str]
    numbers: dict[str, float]
    shapes: dict[str, Shape]
    badges: dict[str, Badge]
    cursors: tuple[Cursor, ...]
    aliases: dict[str, str] = field(default_factory=dict)


def _paths(value: object) -> tuple[str, ...] | None:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, str) and _PATH.fullmatch(v) for v in value):
        return None
    return tuple(value)


def _parse_shape(item: object, here: str, issues: list[Issue]) -> Shape | None:
    allowed = {"id", "fill", "line", "width", "detail", "color"}
    if not isinstance(item, dict) or "id" not in item or not set(item) <= allowed:
        issues.append(Issue(here, _("forma precisa de id e só aceita {keys}").format(keys=", ".join(sorted(allowed)))))
        return None
    fill = _paths(item.get("fill", []))
    line = _paths(item.get("line", []))
    detail = _paths(item.get("detail", []))
    width = item.get("width", 2.0)
    color = item.get("color", "body")
    if not isinstance(item["id"], str) or not _ID.fullmatch(item["id"]):
        issues.append(Issue(here, _("id inválido {id!r}").format(id=item["id"])))
    elif None in (fill, line, detail):
        issues.append(Issue(here, _("fill, line e detail devem conter só comandos e números de caminho SVG")))
    elif not fill and not line:
        issues.append(Issue(here, _("a forma precisa de fill ou line")))
    elif isinstance(width, bool) or not isinstance(width, (int, float)) or not 0.5 <= width <= 6:
        issues.append(Issue(here, _("width de 0,5 a 6")))
    elif color not in _SHAPE_COLORS:
        issues.append(Issue(here, _("color deve ser um de {options}").format(options=", ".join(_SHAPE_COLORS))))
    else:
        assert fill is not None and line is not None and detail is not None
        return Shape(item["id"], fill, line, float(width), " ".join(detail), color)
    return None


def _parse_cursor(
    item: object, here: str, shapes: dict[str, Shape], badges: dict[str, Badge], issues: list[Issue]
) -> Cursor | None:
    allowed = {"name", "shapes", "hotspot", "rotate", "mirror", "badge", "spinner"}
    if not isinstance(item, dict) or not {"name", "hotspot"} <= set(item) or not set(item) <= allowed:
        issues.append(
            Issue(
                here, _("cursor precisa de name e hotspot e só aceita {keys}").format(keys=", ".join(sorted(allowed)))
            )
        )
        return None
    name, hotspot = item["name"], item["hotspot"]
    names = item.get("shapes", [])
    rotate, mirror = item.get("rotate", 0), item.get("mirror", False)
    badge, spinner = item.get("badge", ""), item.get("spinner", "")
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        issues.append(Issue(here, _("nome inválido {name!r}").format(name=name)))
    elif (
        not isinstance(hotspot, list)
        or len(hotspot) != 2
        or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= CANVAS for v in hotspot)
    ):
        issues.append(Issue(here, _("hotspot deve ser [x, y] dentro do quadro de {size}").format(size=CANVAS)))
    elif not isinstance(names, list) or any(n not in shapes for n in names):
        issues.append(Issue(here, _("formas inexistentes em {shapes!r}").format(shapes=names)))
    elif isinstance(rotate, bool) or not isinstance(rotate, (int, float)) or not isinstance(mirror, bool):
        issues.append(Issue(here, _("rotate deve ser número e mirror, verdadeiro ou falso")))
    elif badge and badge not in badges:
        issues.append(Issue(here, _("selo inexistente {badge!r}").format(badge=badge)))
    elif spinner not in ("", "full", "badge") or (spinner == "badge" and badge):
        issues.append(Issue(here, _("spinner deve ser full ou badge, e badge não combina com outro selo")))
    elif not names and spinner != "full":
        issues.append(Issue(here, _("o cursor precisa de formas")))
    else:
        return Cursor(name, tuple(names), (float(hotspot[0]), float(hotspot[1])), float(rotate), mirror, badge, spinner)
    return None


def load_cursor_themes(src_dir: Path, entries: list[dict[str, object]], tokens: Tokens) -> list[CursorTheme]:
    """Lê `[[cursortheme]]` de components.toml e a especificação de cada um."""
    issues: list[Issue] = []
    result: list[CursorTheme] = []
    for index, entry in enumerate(entries):
        where = f"components.toml cursortheme[{index}]"
        if set(entry) != {"id", "spec", "output"} or not all(isinstance(v, str) for v in entry.values()):
            issues.append(Issue(where, _("precisa exatamente de id, spec e output (texto)")))
            continue
        spec = f"src/{entry['spec']}"
        data = read_toml(src_dir / safe_relative(str(entry["spec"])))
        unknown = set(data) - {"style", "shape", "badge", "cursor", "aliases"}
        if unknown:
            issues.append(Issue(spec, _("tabelas desconhecidas: {tables}").format(tables=", ".join(sorted(unknown)))))
        style = data.get("style")
        colors: dict[str, str] = {}
        numbers: dict[str, float] = {}
        if not isinstance(style, dict):
            issues.append(Issue(spec, _("falta [style]")))
            style = {}
        for key in _COLORS:
            ref = style.get(key)
            if not isinstance(ref, str) or ref not in tokens.colors:
                issues.append(Issue(f"{spec} style.{key}", _("token de cor inexistente {token!r}").format(token=ref)))
            else:
                colors[key] = tokens.colors[ref].hex
        for key, (low, high) in _NUMBERS.items():
            value = style.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                issues.append(
                    Issue(f"{spec} style.{key}", _("número de {low} a {high} obrigatório").format(low=low, high=high))
                )
            else:
                numbers[key] = float(value)
        extra = set(style) - set(_COLORS) - set(_NUMBERS)
        if extra:
            issues.append(
                Issue(f"{spec} style", _("chaves desconhecidas: {keys}").format(keys=", ".join(sorted(extra))))
            )

        shapes: dict[str, Shape] = {}
        for number, item in enumerate(data.get("shape", [])):
            shape = _parse_shape(item, f"{spec} shape[{number}]", issues)
            if shape and shape.id in shapes:
                issues.append(Issue(f"{spec} shape[{number}]", _("forma repetida {shape!r}").format(shape=shape.id)))
            elif shape:
                shapes[shape.id] = shape
        badges: dict[str, Badge] = {}
        for number, item in enumerate(data.get("badge", [])):
            here = f"{spec} badge[{number}]"
            if (
                not isinstance(item, dict)
                or not {"id", "line"} <= set(item)
                or not set(item) <= {"id", "line", "color"}
            ):
                issues.append(Issue(here, _("selo precisa de id e line (e aceita color)")))
            elif not isinstance(item["line"], str) or not _PATH.fullmatch(item["line"]):
                issues.append(Issue(here, _("line deve conter só comandos e números de caminho SVG")))
            elif item.get("color", "accent") not in _BADGE_COLORS or item["id"] in badges:
                issues.append(Issue(here, _("cor inválida ou selo repetido")))
            else:
                badges[item["id"]] = Badge(item["id"], item["line"], item.get("color", "accent"))
        cursors: list[Cursor] = []
        for number, item in enumerate(data.get("cursor", [])):
            cursor = _parse_cursor(item, f"{spec} cursor[{number}]", shapes, badges, issues)
            if cursor and any(c.name == cursor.name for c in cursors):
                issues.append(
                    Issue(f"{spec} cursor[{number}]", _("cursor repetido {cursor!r}").format(cursor=cursor.name))
                )
            elif cursor:
                cursors.append(cursor)
        aliases_data = data.get("aliases", {})
        aliases: dict[str, str] = {}
        names = {c.name for c in cursors}
        if not isinstance(aliases_data, dict):
            issues.append(Issue(spec, _("[aliases] deve ser uma tabela nome = cursor")))
            aliases_data = {}
        for alias, target in aliases_data.items():
            if not _NAME.fullmatch(alias) or alias in names:
                issues.append(
                    Issue(f"{spec} aliases", _("apelido inválido ou igual a um cursor: {alias!r}").format(alias=alias))
                )
            elif target not in names:
                issues.append(
                    Issue(
                        f"{spec} aliases",
                        _("{alias} aponta para cursor inexistente {target!r}").format(alias=alias, target=target),
                    )
                )
            else:
                aliases[alias] = target
        if "default" not in names:
            issues.append(Issue(spec, _("falta o cursor default")))
        result.append(
            CursorTheme(
                str(entry["id"]), str(entry["output"]), colors, numbers, shapes, badges, tuple(cursors), aliases
            )
        )
    if issues:
        raise ValidationError(issues)
    return result


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def _transform(cursor: Cursor) -> str:
    steps = []
    if cursor.mirror:
        steps.append(f"translate({CANVAS} 0) scale(-1 1)")
    if cursor.rotate:
        steps.append(f"rotate({_n(cursor.rotate)} {_n(CENTER)} {_n(CENTER)})")
    return f' transform="{" ".join(steps)}"' if steps else ""


def _paint(shape: Shape, colors: dict[str, str]) -> tuple[str, str]:
    """Cor do corpo e do contorno de uma forma: `light` inverte as duas."""
    if shape.color == "light":
        return colors["outline"], colors["body"]
    return colors[shape.color], colors["outline"]


def _outline_pass(shapes: list[Shape], colors: dict[str, str], width: float, *, shadow: bool = False) -> list[str]:
    out = []
    for shape in shapes:
        color = colors["shadow"] if shadow else _paint(shape, colors)[1]
        for d in shape.fill:
            out.append(
                f'<path d="{d}" fill="{color}" stroke="{color}" stroke-width="{_n(width)}" stroke-linejoin="round"/>'
            )
        for d in shape.line:
            out.append(
                f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{_n(shape.width + width)}" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )
    return out


def _fill_pass(shapes: list[Shape], colors: dict[str, str]) -> list[str]:
    out = []
    for shape in shapes:
        color = _paint(shape, colors)[0]
        for d in shape.fill:
            out.append(f'<path d="{d}" fill="{color}"/>')
        for d in shape.line:
            out.append(
                f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{_n(shape.width)}" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )
    for shape in shapes:
        if shape.detail:
            stroke = _paint(shape, colors)[1]
            out.append(
                f'<path d="{shape.detail}" fill="none" stroke="{stroke}" stroke-width="1" stroke-linecap="round"/>'
            )
    return out


def _disc(cx: float, cy: float, r: float) -> str:
    return f"M{_n(cx - r)},{_n(cy)} a{_n(r)},{_n(r)} 0 1 0 {_n(2 * r)},0 a{_n(r)},{_n(r)} 0 1 0 {_n(-2 * r)},0 Z"


def _arc(cx: float, cy: float, r: float) -> str:
    """Arco de 120 graus começando no alto, que gira com o quadro."""
    return f"M{_n(cx)},{_n(cy - r)} A{_n(r)},{_n(r)} 0 0 1 {_n(cx + r * 0.866)},{_n(cy + r * 0.5)}"


def _spinner(cx: float, cy: float, track: float, width: float, angle: float, colors: dict[str, str]) -> list[str]:
    """Trilho discreto (contorno translúcido) e um arco na cor de destaque, girado conforme o quadro."""
    return [
        f'<path d="{_disc(cx, cy, track)}" fill="none" stroke="{colors["outline"]}" '
        f'stroke-opacity="{_n(_TRACK_OPACITY)}" stroke-width="{_n(width)}"/>',
        f'<path d="{_arc(cx, cy, track)}" fill="none" stroke="{colors["accent"]}" stroke-width="{_n(width + 0.2)}" '
        f'stroke-linecap="round" transform="rotate({_n(angle)} {_n(cx)} {_n(cy)})"/>',
    ]


def render_cursor_svg(theme: CursorTheme, cursor: Cursor, frame: int = 0) -> str:
    """Um quadro do cursor em SVG de 32 x 32."""
    c, numbers = theme.colors, theme.numbers
    width = numbers["outline_width"]
    shapes = [theme.shapes[name] for name in cursor.shapes]
    angle = 360 * frame / numbers["frames"]
    body: list[str] = []
    silhouette: list[str] = []
    transform = _transform(cursor)
    if shapes:
        silhouette.append(f"<g{transform}>" + "".join(_outline_pass(shapes, c, width, shadow=True)) + "</g>")
        body.append(f"<g{transform}>" + "".join(_outline_pass(shapes, c, width) + _fill_pass(shapes, c)) + "</g>")
    if cursor.spinner == "full":
        disc = _disc(CENTER, CENTER, 9)
        silhouette.append(f'<path d="{disc}" fill="{c["shadow"]}" stroke="{c["shadow"]}" stroke-width="{_n(width)}"/>')
        body.append(f'<path d="{disc}" fill="{c["body"]}" stroke="{c["outline"]}" stroke-width="{_n(width)}"/>')
        body += _spinner(CENTER, CENTER, 5.5, 2.2, angle, c)
    if cursor.badge or cursor.spinner == "badge":
        bx, by = BADGE_CENTER
        disc = _disc(bx, by, BADGE_RADIUS)
        silhouette.append(f'<path d="{disc}" fill="{c["shadow"]}" stroke="{c["shadow"]}" stroke-width="{_n(width)}"/>')
        badge = theme.badges.get(cursor.badge)
        # Selo: disco colorido com o símbolo claro. O giro do "progress" vai num disco escuro.
        fill = c[badge.color] if badge is not None else c["body"]
        body.append(f'<path d="{disc}" fill="{fill}" stroke="{c["outline"]}" stroke-width="{_n(width * 0.75)}"/>')
        if badge is None:
            body += _spinner(bx, by, 3.4, 1.6, angle, c)
        else:
            body.append(
                f'<path d="{badge.line}" fill="none" stroke="{c["outline"]}" stroke-width="1.6" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )
    shadow = ""
    if numbers["shadow_blur"] > 0:
        shadow = (
            f'<filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">'
            f'<feGaussianBlur stdDeviation="{_n(numbers["shadow_blur"])}"/></filter>'
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!-- Gerado pelo Matiz a partir dos tokens do tema e de src/cursors/. Não edite. -->\n"
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS}" height="{CANVAS}" viewBox="0 0 {CANVAS} {CANVAS}">\n'
        f"  <defs>{shadow}</defs>\n"
        f'  <g opacity="{_n(numbers["shadow_opacity"])}" transform="translate(0 1)"'
        + (' filter="url(#shadow)"' if shadow else "")
        + ">"
        + "".join(silhouette)
        + "</g>\n  "
        + "".join(body)
        + "\n</svg>\n"
    )


def _frames(theme: CursorTheme, cursor: Cursor) -> int:
    return int(theme.numbers["frames"]) if cursor.spinner else 1


def render_metadata(theme: CursorTheme, cursor: Cursor) -> str:
    count = _frames(theme, cursor)
    entries = []
    for frame in range(count):
        entry: dict[str, object] = {"filename": _frame_name(cursor.name, frame, count)}
        if count > 1:
            entry["delay"] = int(theme.numbers["frame_delay"])
        entry |= {"hotspot_x": cursor.hotspot[0], "hotspot_y": cursor.hotspot[1], "nominal_size": NOMINAL}
        entries.append(entry)
    return json.dumps(entries, indent=4, ensure_ascii=False) + "\n"


def _frame_name(name: str, frame: int, count: int) -> str:
    return f"{name}.svg" if count == 1 else f"{name}-{frame + 1:02d}.svg"


def render_index(tokens: Tokens) -> str:
    return "\n".join(
        [
            "# Gerado por matiz a partir de src/cursors/cursors.toml. Não edite.",
            "[Icon Theme]",
            f"Name={tokens.values['meta.name']}",
            f"Comment=Cursores do tema {tokens.values['meta.name']}; o que faltar vem do Breeze",
            "Inherits=breeze_cursors",
            "",
        ]
    )


def render_scalable(theme: CursorTheme, tokens: Tokens) -> dict[str, str]:
    """index.theme e cursors_scalable/: um diretório por cursor e por apelido (cópias)."""
    base = theme.output.format(id=tokens.id)
    files = {f"{base}/index.theme": render_index(tokens)}
    by_name = {cursor.name: cursor for cursor in theme.cursors}
    for name, cursor in [*((c.name, c) for c in theme.cursors), *((a, by_name[t]) for a, t in theme.aliases.items())]:
        count = _frames(theme, cursor)
        files[f"{base}/cursors_scalable/{name}/metadata.json"] = render_metadata(theme, cursor)
        for frame in range(count):
            files[f"{base}/cursors_scalable/{name}/{_frame_name(cursor.name, frame, count)}"] = render_cursor_svg(
                theme, cursor, frame
            )
    return files


def render_xcursors(theme: CursorTheme, tokens: Tokens, scalable: dict[str, str]) -> dict[str, bytes]:
    """Arquivos XCursor (cursors/<nome>) feitos pelo kcursorgen a partir dos SVGs já gerados.

    Só os cursores de verdade passam pelo kcursorgen; cada apelido recebe uma cópia do arquivo do
    seu cursor (o instalador não instala links simbólicos).
    """
    tool = shutil.which(KCURSORGEN)
    missing_tools = [
        _("{tool} (pacote {package})").format(tool=name, package=package)
        for name, package in ((KCURSORGEN, "breeze"), (XCURSORGEN, "xorg-xcursorgen"))
        if shutil.which(name) is None
    ]
    if tool is None or missing_tools:
        raise ValidationError(
            [Issue(_("cursores"), _("para gerar os XCursor falta: {tools}").format(tools=", ".join(missing_tools)))]
        )
    base = theme.output.format(id=tokens.id)
    prefix = f"{base}/cursors_scalable/"
    names = {cursor.name for cursor in theme.cursors}
    with tempfile.TemporaryDirectory(prefix="matiz-cursors-") as tmp:
        svg_dir, out_dir = Path(tmp, "svg"), Path(tmp, "xcursor")
        for path, text in scalable.items():
            if path.startswith(prefix) and path[len(prefix) :].split("/", 1)[0] in names:
                target = svg_dir / path[len(prefix) :]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
        out_dir.mkdir()
        done = subprocess.run(
            [
                tool,
                "--svg-theme-to-xcursor",
                "--svg-dir",
                str(svg_dir),
                "--xcursor-dir",
                str(out_dir),
                "--sizes",
                ",".join(str(size) for size in XCURSOR_SIZES),
                "--scales",
                "1",
            ],
            capture_output=True,
            text=True,
            check=False,
            # Sem tela: o kcursorgen só desenha em memória. Os avisos do Qt vão para stderr.
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"},
        )
        if done.returncode != 0:
            raise ValidationError(
                [
                    Issue(
                        _("cursores"),
                        _("kcursorgen falhou ({code}): {error}").format(
                            code=done.returncode, error=done.stderr.strip()
                        ),
                    )
                ]
            )
        made = {path.name: path.read_bytes() for path in out_dir.iterdir() if path.is_file()}
    missing = sorted(names - set(made))
    if missing:
        raise ValidationError(
            [Issue(_("cursores"), _("kcursorgen não gerou: {cursors}").format(cursors=", ".join(missing)))]
        )
    files = {f"{base}/cursors/{name}": made[name] for name in sorted(names)}
    for alias, cursor_name in theme.aliases.items():
        files[f"{base}/cursors/{alias}"] = made[cursor_name]
    return files


def validate_metadata(text: str, where: str) -> list[Issue]:
    """metadata.json de cursors_scalable: lista de quadros com arquivo, ponto ativo e tamanho."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [Issue(where, _("JSON inválido: {error}").format(error=exc))]
    required = {"filename", "hotspot_x", "hotspot_y", "nominal_size"}
    if not isinstance(data, list) or not data:
        return [Issue(where, _("a raiz deve ser uma lista de quadros"))]
    for index, entry in enumerate(data):
        if not isinstance(entry, dict) or not required <= set(entry) or not set(entry) <= required | {"delay"}:
            return [
                Issue(
                    f"{where}[{index}]",
                    _("cada quadro precisa de {keys} (e delay, se animado)").format(keys=", ".join(sorted(required))),
                )
            ]
        if len(data) > 1 and "delay" not in entry:
            return [Issue(f"{where}[{index}]", _("quadro de cursor animado sem delay"))]
    return []


def validate_xcursors(theme: CursorTheme, tokens: Tokens, files: dict[str, bytes]) -> list[Issue]:
    """Um arquivo XCursor por cursor e por apelido, nada além, cada um com todos os tamanhos e quadros."""
    base = f"{theme.output.format(id=tokens.id)}/cursors/"
    by_name = {cursor.name: cursor for cursor in theme.cursors}
    expected = {name: by_name[name] for name in by_name} | {a: by_name[t] for a, t in theme.aliases.items()}
    got = {path.removeprefix(base): data for path, data in files.items() if path.startswith(base)}
    issues = [Issue(path, _("arquivo XCursor fora do tema")) for path in files if not path.startswith(base)]
    issues += [Issue(f"{base}{name}", _("XCursor ausente")) for name in sorted(set(expected) - set(got))]
    issues += [
        Issue(f"{base}{name}", _("XCursor sem cursor correspondente")) for name in sorted(set(got) - set(expected))
    ]
    for name in sorted(set(got) & set(expected)):
        issues += validate_xcursor(got[name], _frames(theme, expected[name]), f"{base}{name}")
    return issues


def validate_xcursor(data: bytes, frames: int, where: str) -> list[Issue]:
    """Cabeçalho `Xcur` e uma imagem por tamanho e quadro."""
    if len(data) < 16 or data[:4] != b"Xcur":
        return [Issue(where, _("não é um arquivo XCursor"))]
    count = int.from_bytes(data[12:16], "little")
    expected = len(XCURSOR_SIZES) * frames
    if count != expected:
        return [
            Issue(
                where,
                _("{count} imagens; esperado {expected} ({sizes} tamanhos x {frames} quadros)").format(
                    count=count, expected=expected, sizes=len(XCURSOR_SIZES), frames=frames
                ),
            )
        ]
    return []
