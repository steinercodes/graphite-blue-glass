"""Tema Kvantum (estilo dos aplicativos Qt Widgets), gerado a partir dos tokens.

O Kvantum desenha cada widget com objetos de um SVG, achados pelo `id`
(Theme-Making.pdf do Kvantum 1.1.9):

- painéis de nove peças: `<nome>-<estado>-<peça>` (moldura) e `<nome>-<estado>`
  (interior), nos estados normal, focused (mouse em cima), pressed, toggled e
  disabled. Elementos sem estado (o foco) usam `<nome>-<peça>`;
- `expand-<nome>-normal`: marcador que faz o Kvantum arredondar os cantos até
  metade de `frame.expansion`, com a moldura fina definida no `.kvconfig`. As
  peças são desenhadas com o tamanho do raio, para que a borda saia com 1 px;
- indicadores: setas, caixas de seleção, botão de fechar, linhas separadoras.

A especificação (`src/kvantum/theme.toml`) diz que cores e raios cada elemento
usa, sempre por referência a tokens. O `.kvconfig` vem de um template comum;
`validate_theme` confere que tudo o que ele cita existe no SVG.
"""

from __future__ import annotations

import configparser
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from matiz.errors import Issue, ValidationError
from matiz.frames import PIECES, SIDES, TILE, Svg, corner_piece, edge_piece
from matiz.fsutil import safe_relative
from matiz.i18n import _
from matiz.kvantum_keys import KVANTUM_KEYS
from matiz.tokens import OPACITY_KEYS, Tokens, read_toml

STATES = ("normal", "focused", "pressed", "toggled", "disabled")
ARROWS = ("up", "down", "left", "right")
GLYPH_KINDS = ("arrows", "tree", "close", "check", "radio", "knob")
LINE_KINDS = ("hline", "vline")
BOX = 16  # lado do quadro de desenho dos indicadores; o Kvantum os escala para indicator.size
_NONE = "none"


@dataclass(frozen=True)
class Paint:
    """Pintura de um estado: cores (token ou None) e opacidade."""

    fill: str | None
    border: str | None
    alpha: float
    surface: str | None


@dataclass(frozen=True)
class Panel:
    name: str
    radius: str
    expand: bool
    stateless: bool
    states: dict[str, Paint]


@dataclass(frozen=True)
class Glyph:
    name: str
    kind: str
    colors: dict[str, str]  # estado (ou papel, nas caixas de seleção) -> token de cor


@dataclass(frozen=True)
class Line:
    id: str
    kind: str
    color: str
    alpha: float


@dataclass(frozen=True)
class KvantumSpec:
    id: str
    output: str
    panels: tuple[Panel, ...]
    glyphs: tuple[Glyph, ...]
    lines: tuple[Line, ...]
    blanks: tuple[str, ...]


def _color_ref(value: object, tokens: Tokens, where: str, issues: list[Issue], allow_none: bool) -> str | None:
    if allow_none and value == _NONE:
        return None
    if not isinstance(value, str) or value not in tokens.colors:
        issues.append(Issue(where, _("token de cor inexistente {token!r}").format(token=value)))
        return None
    return value


def _alpha(value: object, where: str, issues: list[Issue]) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        issues.append(Issue(where, _("alpha deve ser um número de 0 a 1")))
        return 1.0
    return float(value)


def _paint(data: object, tokens: Tokens, where: str, issues: list[Issue]) -> Paint:
    if not isinstance(data, dict) or not set(data) <= {"fill", "border", "alpha", "surface"} or not data:
        issues.append(Issue(where, _("estado precisa de fill e/ou border (e opcionalmente alpha e surface)")))
        return Paint(None, None, 1.0, None)
    fill = _color_ref(data.get("fill", _NONE), tokens, f"{where}.fill", issues, allow_none=True)
    border = _color_ref(data.get("border", _NONE), tokens, f"{where}.border", issues, allow_none=True)
    surface = data.get("surface")
    if surface is not None and surface not in OPACITY_KEYS:
        issues.append(Issue(f"{where}.surface", _("deve ser uma de {options}").format(options=", ".join(OPACITY_KEYS))))
        surface = None
    return Paint(fill, border, _alpha(data.get("alpha", 1), f"{where}.alpha", issues), surface)


_NAME = re.compile(r"[a-z][a-z0-9-]*")


def _panel(item: object, tokens: Tokens, where: str, issues: list[Issue]) -> Panel | None:
    allowed = {"name", "radius", "expand", "stateless", "states"}
    if not isinstance(item, dict) or not {"name", "radius", "states"} <= set(item) or not set(item) <= allowed:
        issues.append(Issue(where, _("painel precisa de name, radius e states (expand e stateless opcionais)")))
        return None
    name = item["name"]
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        issues.append(Issue(where, _("nome inválido {name!r}").format(name=name)))
        return None
    radius = item["radius"]
    value = tokens.values.get(radius) if isinstance(radius, str) else None
    if not isinstance(value, int) or isinstance(value, bool) or value < _int(tokens, "geometry.border_width"):
        issues.append(
            Issue(where, _("radius: token inteiro (não menor que a borda) inexistente {token!r}").format(token=radius))
        )
        return None
    states = item["states"]
    stateless = item.get("stateless", False) is True
    expected = {"normal"} if stateless else None
    if not isinstance(states, dict) or "normal" not in states or not set(states) <= set(STATES):
        issues.append(Issue(where, _("states precisa de normal e só aceita {states}").format(states=", ".join(STATES))))
        return None
    if expected is not None and set(states) != expected:
        issues.append(Issue(where, _("elemento sem estado só tem normal")))
    paints = {state: _paint(states[state], tokens, f"{where}.states.{state}", issues) for state in states}
    return Panel(name, radius, item.get("expand", False) is True, stateless, paints)


def _glyph(item: object, tokens: Tokens, where: str, issues: list[Issue]) -> Glyph | None:
    if not isinstance(item, dict) or set(item) != {"name", "kind", "colors"}:
        issues.append(Issue(where, _("indicador precisa exatamente de name, kind e colors")))
        return None
    name, kind, colors = item["name"], item["kind"], item["colors"]
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        issues.append(Issue(where, _("nome inválido {name!r}").format(name=name)))
        return None
    if kind not in GLYPH_KINDS:
        issues.append(Issue(where, _("kind deve ser um de {options}").format(options=", ".join(GLYPH_KINDS))))
        return None
    roles = _ROLES[kind]
    if not isinstance(colors, dict) or set(colors) != set(roles):
        issues.append(Issue(where, _("colors precisa exatamente de {roles}").format(roles=", ".join(roles))))
        return None
    refs = {role: _color_ref(colors[role], tokens, f"{where}.colors.{role}", issues, False) for role in roles}
    return Glyph(name, kind, {role: ref for role, ref in refs.items() if ref is not None})


_STATE_ROLES = STATES
_BOX_ROLES = ("box", "border", "border_focused", "checked", "checked_focused", "mark")
_KNOB_ROLES = ("fill", "fill_focused", "border")
_ROLES: dict[str, tuple[str, ...]] = {
    "arrows": _STATE_ROLES,
    "tree": _STATE_ROLES,
    "close": _STATE_ROLES,
    "check": _BOX_ROLES,
    "radio": _BOX_ROLES,
    "knob": _KNOB_ROLES,
}


def _line(item: object, tokens: Tokens, where: str, issues: list[Issue]) -> Line | None:
    if not isinstance(item, dict) or not {"id", "kind", "color"} <= set(item) <= {"id", "kind", "color", "alpha"}:
        issues.append(Issue(where, _("linha precisa de id, kind e color (alpha opcional)")))
        return None
    if not isinstance(item["id"], str) or not _NAME.fullmatch(item["id"]) or item["kind"] not in LINE_KINDS:
        issues.append(Issue(where, _("id inválido ou kind fora de {options}").format(options=", ".join(LINE_KINDS))))
        return None
    color = _color_ref(item["color"], tokens, f"{where}.color", issues, False)
    if color is None:
        return None
    return Line(item["id"], item["kind"], color, _alpha(item.get("alpha", 1), f"{where}.alpha", issues))


def load_kvantum(src_dir: Path, entries: list[dict[str, object]], tokens: Tokens) -> list[KvantumSpec]:
    """Lê `[[kvantum]]` de components.toml e a especificação que cada um aponta."""
    issues: list[Issue] = []
    result: list[KvantumSpec] = []
    for index, entry in enumerate(entries):
        where = f"components.toml kvantum[{index}]"
        if set(entry) != {"id", "spec", "output"} or not all(isinstance(v, str) for v in entry.values()):
            issues.append(Issue(where, _("precisa exatamente de id, spec e output (texto)")))
            continue
        spec_name = f"src/{entry['spec']}"
        data = read_toml(src_dir / safe_relative(str(entry["spec"])))
        unknown = set(data) - {"panel", "glyph", "line", "blank"}
        if unknown:
            issues.append(
                Issue(spec_name, _("tabelas desconhecidas: {tables}").format(tables=", ".join(sorted(unknown))))
            )
        panels = [
            _panel(item, tokens, f"{spec_name} panel[{n}]", issues) for n, item in enumerate(_list(data, "panel"))
        ]
        glyphs = [
            _glyph(item, tokens, f"{spec_name} glyph[{n}]", issues) for n, item in enumerate(_list(data, "glyph"))
        ]
        lines = [_line(item, tokens, f"{spec_name} line[{n}]", issues) for n, item in enumerate(_list(data, "line"))]
        blank_data = data.get("blank", {})
        blanks = blank_data.get("ids", []) if isinstance(blank_data, dict) else None
        if not isinstance(blanks, list) or not all(isinstance(b, str) and _NAME.fullmatch(b) for b in blanks):
            issues.append(Issue(f"{spec_name} blank", _("ids deve ser uma lista de ids")))
            blanks = []
        spec = KvantumSpec(
            str(entry["id"]),
            str(entry["output"]),
            tuple(p for p in panels if p is not None),
            tuple(g for g in glyphs if g is not None),
            tuple(line for line in lines if line is not None),
            tuple(blanks),
        )
        ids = element_ids(spec)
        repeated = sorted({i for i in ids if ids.count(i) > 1})
        if repeated:
            issues.append(Issue(spec_name, _("ids repetidos: {ids}").format(ids=", ".join(repeated[:5]))))
        result.append(spec)
    if issues:
        raise ValidationError(issues)
    return result


def _list(data: dict[str, object], key: str) -> list[object]:
    value = data.get(key, [])
    return value if isinstance(value, list) else [value]


def _int(tokens: Tokens, path: str) -> int:
    value = tokens.values[path]
    assert isinstance(value, int) and not isinstance(value, bool)
    return value


def _n(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


# --- Ids ---------------------------------------------------------------------------


def _panel_prefixes(panel: Panel) -> list[str]:
    if panel.stateless:
        return [panel.name]
    return [f"{panel.name}-{state}" for state in panel.states]


def _glyph_ids(glyph: Glyph) -> list[str]:
    if glyph.kind == "arrows":
        return [f"{glyph.name}-{d}-{s}" for d in (*ARROWS, "plus", "minus") for s in STATES]
    if glyph.kind == "tree":
        return [f"{glyph.name}-{d}-{s}" for d in ("plus", "minus") for s in STATES]
    if glyph.kind == "close":
        return [f"{glyph.name}-close-{s}" for s in STATES]
    if glyph.kind == "knob":
        return [f"{glyph.name}-{s}" for s in ("normal", "focused", "pressed", "disabled")]
    variants = ["", "checked-"] + (["tristate-"] if glyph.kind == "check" else [])
    return [f"{glyph.name}-{v}{s}" for v in variants for s in ("normal", "focused", "pressed", "disabled")]


def element_ids(spec: KvantumSpec) -> list[str]:
    """Todos os ids que o SVG deve conter, na ordem em que são desenhados."""
    ids: list[str] = []
    for panel in spec.panels:
        for prefix in _panel_prefixes(panel):
            ids.extend(f"{prefix}-{piece}" if piece != "center" else prefix for piece in PIECES)
        if panel.expand:
            ids.append(f"expand-{panel.name}-normal")
    for glyph in spec.glyphs:
        ids.extend(_glyph_ids(glyph))
    ids.extend(line.id for line in spec.lines)
    ids.extend(spec.blanks)
    return ids


# --- Desenho -----------------------------------------------------------------------


@dataclass(frozen=True)
class _Ink:
    color: str
    opacity: float


def _ink(tokens: Tokens, ref: str | None, alpha: float) -> _Ink:
    """Cor resolvida; sem cor vira tinta invisível, que mantém o tamanho das peças."""
    if ref is None:
        return _Ink("#000000", 0.0)
    return _Ink(tokens.colors[ref].hex, alpha)


def _draw_panel(svg: Svg, tokens: Tokens, mode: str, panel: Panel, y0: float) -> float:
    r = _int(tokens, panel.radius)
    b = _int(tokens, "geometry.border_width")
    span = 2 * r + TILE
    x = 0.0
    for state, prefix in zip(panel.states, _panel_prefixes(panel), strict=True):
        paint = panel.states[state]
        opacity = paint.alpha * (tokens.modes[mode].opacity[paint.surface] if paint.surface else 1.0)
        fill = _ink(tokens, paint.fill, opacity)
        border = _ink(tokens, paint.border, paint.alpha)
        xs = (x, x + r, x + r + TILE)
        ys = (y0, y0 + r, y0 + r + TILE)
        for i, piece in enumerate(PIECES):
            px, py = xs[i % 3], ys[i // 3]
            element = f"{prefix}-{piece}"
            if piece == "center":
                svg.piece(
                    prefix,
                    f'    <rect x="{_n(px)}" y="{_n(py)}" width="{TILE}" height="{TILE}" fill="{fill.color}" '
                    f'fill-opacity="{_n(fill.opacity)}"/>\n',
                )
            elif piece in SIDES:
                edge_piece(svg, element, px, py, piece, r, b, fill.color, border.color, fill.opacity, border.opacity)
            else:
                corner_piece(svg, element, piece, px, py, r, b, fill.color, border.color, fill.opacity, border.opacity)
        x += span + 4
    if panel.expand:
        svg.rect(f"expand-{panel.name}-normal", x, y0, 4, 4)
    return y0 + span + 4


_CHEVRON = {  # pontas da seta em um quadro de 16 x 16
    "up": "M4,10 L8,6 L12,10",
    "down": "M4,6 L8,10 L12,6",
    "left": "M10,4 L6,8 L10,12",
    "right": "M6,4 L10,8 L6,12",
    "plus": "M4,8 L12,8 M8,4 L8,12",
    "minus": "M4,8 L12,8",
}


def _box(svg: Svg, element_id: str, x: float, y: float, content: str) -> None:
    """Indicador num quadro fixo: o retângulo invisível dá o tamanho, o desenho fica centrado."""
    svg.piece(
        element_id,
        f'    <rect x="{_n(x)}" y="{_n(y)}" width="{BOX}" height="{BOX}" fill="#000000" fill-opacity="0"/>\n'
        f'    <g transform="translate({_n(x)},{_n(y)})">\n{content}    </g>\n',
    )


def _stroke(path: str, color: str, opacity: float = 1.0) -> str:
    return (
        f'      <path d="{path}" fill="none" stroke="{color}" stroke-opacity="{_n(opacity)}" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/>\n'
    )


def _draw_glyph(svg: Svg, tokens: Tokens, glyph: Glyph, y0: float) -> float:
    color = {role: tokens.colors[ref].hex for role, ref in glyph.colors.items()}
    x = 0.0
    if glyph.kind in {"arrows", "tree", "close"}:
        if glyph.kind == "arrows":
            shapes = {d: _CHEVRON[d] for d in (*ARROWS, "plus", "minus")}
        elif glyph.kind == "tree":  # fechado aponta para a direita, aberto para baixo
            shapes = {"plus": _CHEVRON["right"], "minus": _CHEVRON["down"]}
        else:
            shapes = {"close": "M5,5 L11,11 M11,5 L5,11"}
        for direction, path in shapes.items():
            for state in STATES:
                _box(svg, f"{glyph.name}-{direction}-{state}", x, y0, _stroke(path, color[state]))
                x += BOX + 4
        return y0 + BOX + 4
    if glyph.kind == "knob":  # alça redonda dos sliders
        for state in ("normal", "focused", "pressed", "disabled"):
            fill = color["fill_focused" if state in {"focused", "pressed"} else "fill"]
            opacity = 0.45 if state == "disabled" else 1.0
            _box(
                svg,
                f"{glyph.name}-{state}",
                x,
                y0,
                f'      <circle cx="8" cy="8" r="7" fill="{fill}" fill-opacity="{_n(opacity)}" '
                f'stroke="{color["border"]}" stroke-opacity="{_n(opacity)}" stroke-width="1"/>\n',
            )
            x += BOX + 4
        return y0 + BOX + 4
    radius = 4.0 if glyph.kind == "check" else BOX / 2 - 1
    marks = {"": "", "checked-": "check", "tristate-": "dash"}
    if glyph.kind == "radio":
        marks.pop("tristate-")
    for variant, mark in marks.items():
        for state in ("normal", "focused", "pressed", "disabled"):
            on = bool(mark)
            fill = color["checked_focused" if state == "focused" else "checked"] if on else color["box"]
            border = fill if on else color["border_focused" if state in {"focused", "pressed"} else "border"]
            opacity = 0.45 if state == "disabled" else 1.0
            body = (
                f'      <rect x="1" y="1" width="14" height="14" rx="{_n(radius)}" fill="{fill}" '
                f'fill-opacity="{_n(opacity)}" stroke="{border}" stroke-opacity="{_n(opacity)}" stroke-width="1"/>\n'
            )
            if mark == "check" and glyph.kind == "check":
                body += _stroke("M4.5,8.2 L7,10.6 L11.5,5.6", color["mark"], opacity)
            elif mark == "check":
                body += f'      <circle cx="8" cy="8" r="3" fill="{color["mark"]}" fill-opacity="{_n(opacity)}"/>\n'
            elif mark == "dash":
                body += _stroke("M5,8 L11,8", color["mark"], opacity)
            _box(svg, f"{glyph.name}-{variant}{state}", x, y0, body)
            x += BOX + 4
    return y0 + BOX + 4


def _draw_line(svg: Svg, tokens: Tokens, line: Line, x: float, y0: float) -> None:
    color = tokens.colors[line.color].hex
    # Quadro de 8 x 8 com a linha de 1 px no meio, na direção pedida.
    rect = (x, y0 + 3.5, 8, 1) if line.kind == "hline" else (x + 3.5, y0, 1, 8)
    svg.piece(
        line.id,
        f'    <rect x="{_n(x)}" y="{_n(y0)}" width="8" height="8" fill="#000000" fill-opacity="0"/>\n'
        f'    <rect x="{_n(rect[0])}" y="{_n(rect[1])}" width="{_n(rect[2])}" height="{_n(rect[3])}" '
        f'fill="{color}" fill-opacity="{_n(line.alpha)}"/>\n',
    )


def render_svg(spec: KvantumSpec, tokens: Tokens, mode: str) -> str:
    svg = Svg()
    y = 0.0
    for panel in spec.panels:
        y = _draw_panel(svg, tokens, mode, panel, y)
    for glyph in spec.glyphs:
        y = _draw_glyph(svg, tokens, glyph, y)
    for index, line in enumerate(spec.lines):
        _draw_line(svg, tokens, line, index * 12, y)
    y += 12
    for index, element in enumerate(spec.blanks):
        svg.piece(
            element, f'    <rect x="{index * 6}" y="{_n(y)}" width="4" height="4" fill="#000000" fill-opacity="0"/>\n'
        )
    y += 8
    width = max(
        (4 * (2 * _int(tokens, p.radius) + TILE + 4) + 8 for p in spec.panels),
        default=0,
    )
    width = max(width, 6 * 5 * (BOX + 4), 12 * len(spec.lines) + 8, 6 * len(spec.blanks) + 8, 64)
    header = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<!-- {tokens.name}: tema Kvantum, modo {tokens.modes[mode].title}. "
        "Gerado pelo Matiz a partir dos tokens do tema e de src/kvantum/. Não edite. -->\n"
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_n(width)}" height="{_n(y)}" '
        f'viewBox="0 0 {_n(width)} {_n(y)}">\n'
    )
    return header + "".join(svg.body) + "</svg>\n"


def namespace(spec: KvantumSpec, tokens: Tokens) -> dict[str, object]:
    """Valores derivados para o template do `.kvconfig`: raio e expansão de cada painel.

    `kvantum.<painel>.expansion` é o dobro do raio: o Kvantum arredonda os cantos até
    metade da expansão. Hífens do nome viram sublinhados (`progress-pattern`).
    """
    values: dict[str, object] = {}
    for panel in spec.panels:
        key = panel.name.replace("-", "_")
        radius = _int(tokens, panel.radius)
        values[f"kvantum.{key}.radius"] = radius
        values[f"kvantum.{key}.expansion"] = 2 * radius
    return values


def render_kvantum(spec: KvantumSpec, tokens: Tokens, mode: str) -> dict[str, str]:
    output = spec.output.format(id=tokens.id, mode=tokens.modes[mode].title)
    return {output: render_svg(spec, tokens, mode)}


# --- Validação cruzada do .kvconfig com o SVG ----------------------------------------------


def validate_theme(kvconfig: str, svg: str, where: str) -> list[Issue]:
    """Confere as chaves do `.kvconfig` e que cada elemento citado existe no SVG gerado.

    Um elemento ausente não quebra o Kvantum: ele cai no tema padrão e mistura
    identidades sem aviso. Por isso a ausência é erro aqui.
    """
    issues: list[Issue] = []
    ids = {node.get("id", "") for node in ET.fromstring(svg).iter()} - {""}
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=True)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(kvconfig, source=where)
    for section in parser.sections():
        values = parser[section]
        unknown = sorted(set(values) - KVANTUM_KEYS)
        if unknown:
            issues.append(
                Issue(
                    where,
                    _("[{section}] chaves que o Kvantum 1.1.9 não lê: {keys}").format(
                        section=section, keys=", ".join(unknown)
                    ),
                )
            )
        frame_name = values.get("frame.element")
        drawn = frame_name is not None and ({f"{frame_name}-normal-top", f"{frame_name}-top"} & ids)
        if frame_name and values.get("frame", "true") == "true" and not drawn:  # "-top": sem estado (foco)
            issues.append(
                Issue(
                    where,
                    _("[{section}] frame.element={element}: sem peças no SVG").format(
                        section=section, element=frame_name
                    ),
                )
            )
        interior = values.get("interior.element")
        if interior and values.get("interior", "true") == "true" and f"{interior}-normal" not in ids:
            issues.append(
                Issue(
                    where,
                    _("[{section}] interior.element={element}: sem {element}-normal no SVG").format(
                        section=section, element=interior
                    ),
                )
            )
        indicator = values.get("indicator.element")
        if indicator and not any(i.startswith(f"{indicator}-") for i in ids):
            issues.append(
                Issue(
                    where,
                    _("[{section}] indicator.element={element}: nada no SVG").format(
                        section=section, element=indicator
                    ),
                )
            )
        expansion = values.get("frame.expansion")
        if frame_name and expansion and expansion != "0" and f"expand-{frame_name}-normal" not in ids:
            issues.append(
                Issue(
                    where,
                    _("[{section}] frame.expansion sem o marcador expand-{element}-normal").format(
                        section=section, element=frame_name
                    ),
                )
            )
    return issues
