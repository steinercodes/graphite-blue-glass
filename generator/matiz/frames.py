"""Molduras SVG do tema do Plasma (FrameSvg), geradas a partir dos tokens.

O Plasma desenha painéis, menus e dicas esticando um SVG dividido em nove
peças (`topleft`, `top`, ..., `center`). Também lê:

- `hint-<lado>-margin`: espaço interno do conteúdo;
- `mask-<peça>`: forma da região de blur (só nas variantes translúcidas);
- `shadow-<peça>` e `shadow-hint-<lado>-margin`: sombra desenhada pelo KWin.

O Plasma escolhe a pasta conforme o compositor: `translucent/` com blur,
a raiz sem blur, `opaque/` sem composição e `solid/` para painéis opacos.
Todas as variantes são geradas nos dois modos: se faltar uma, o Plasma
recorre ao tema padrão (Breeze) e mistura identidades. Só `translucent/` do
Glass usa a opacidade do nível; as demais são opacas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from matiz.color import Color
from matiz.errors import Issue, ValidationError
from matiz.fsutil import safe_relative
from matiz.i18n import _
from matiz.tokens import OPACITY_KEYS, Tokens, read_toml

VARIANTS: dict[str, str] = {"base": "", "opaque": "opaque/", "solid": "solid/", "translucent": "translucent/"}
PIECES = ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright")
SIDES = ("top", "bottom", "left", "right")
TILE = 16  # tamanho das peças esticáveis (bordas e centro); não afeta o resultado na tela


@dataclass(frozen=True)
class FrameSpec:
    file: str
    surface: str
    fill: str
    border: str
    radius: str


@dataclass(frozen=True)
class FrameSet:
    id: str
    output: str
    frames: tuple[FrameSpec, ...]


def load_framesets(src_dir: Path, entries: list[dict[str, object]], tokens: Tokens) -> list[FrameSet]:
    """Lê `[[frameset]]` de components.toml e as especificações que eles apontam."""
    issues: list[Issue] = []
    result: list[FrameSet] = []
    for index, entry in enumerate(entries):
        where = f"components.toml frameset[{index}]"
        if set(entry) != {"id", "spec", "output"} or not all(isinstance(v, str) for v in entry.values()):
            issues.append(Issue(where, _("precisa exatamente de id, spec e output (texto)")))
            continue
        spec_path = src_dir / safe_relative(str(entry["spec"]))
        data = read_toml(spec_path)
        frames: list[FrameSpec] = []
        items = data.get("frame")
        if not isinstance(items, list) or not items:
            issues.append(Issue(f"src/{entry['spec']}", _("deve conter ao menos um [[frame]]")))
            continue
        for number, item in enumerate(items):
            here = f"src/{entry['spec']} frame[{number}]"
            if not isinstance(item, dict) or set(item) != {"file", "surface", "fill", "border", "radius"}:
                issues.append(Issue(here, _("precisa exatamente de file, surface, fill, border e radius")))
                continue
            frame = FrameSpec(**{key: str(value) for key, value in item.items()})
            if re.fullmatch(r"(dialogs|widgets)/[a-z-]+\.svg", frame.file) is None:
                issues.append(Issue(here, _("arquivo inesperado {file!r}").format(file=frame.file)))
            if frame.surface not in OPACITY_KEYS:
                issues.append(
                    Issue(here, _("surface deve ser uma de {options}").format(options=", ".join(OPACITY_KEYS)))
                )
            for key in ("fill", "border"):
                if getattr(frame, key) not in tokens.colors:
                    issues.append(
                        Issue(
                            here,
                            _("{key}: token de cor inexistente {token!r}").format(key=key, token=getattr(frame, key)),
                        )
                    )
            radius = tokens.values.get(frame.radius)
            if not isinstance(radius, int) or isinstance(radius, bool):
                issues.append(Issue(here, _("radius: token inteiro inexistente {token!r}").format(token=frame.radius)))
            elif radius < _int(tokens, "geometry.border_width"):
                issues.append(Issue(here, _("o raio não pode ser menor que a borda")))
            frames.append(frame)
        files = [frame.file for frame in frames]
        if len(set(files)) != len(files):
            issues.append(Issue(f"src/{entry['spec']}", _("arquivo de moldura repetido")))
        result.append(FrameSet(str(entry["id"]), str(entry["output"]), tuple(frames)))
    if issues:
        raise ValidationError(issues)
    return result


def _int(tokens: Tokens, path: str) -> int:
    value = tokens.values[path]
    assert isinstance(value, int) and not isinstance(value, bool)
    return value


def _n(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def _opacity(value: float) -> str:
    """Atributo de opacidade, omitido quando opaco (mantém as molduras do Plasma como antes)."""
    return "" if value == 1 else f' fill-opacity="{_n(value)}"'


class Svg:
    """Corpo de um SVG montado peça a peça (molduras do Plasma e tema Kvantum)."""

    def __init__(self) -> None:
        self.defs: list[str] = []
        self.body: list[str] = []

    def piece(self, element_id: str, content: str) -> None:
        self.body.append(f'  <g id="{element_id}">\n{content}  </g>\n')

    def rect(self, element_id: str, x: float, y: float, w: float, h: float) -> None:
        self.body.append(
            f'  <rect id="{element_id}" x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" fill="#FF00FF"/>\n'
        )


def _quarter(r: float, b: float) -> tuple[str, str]:
    """Canto superior esquerdo de raio r com borda b, em coordenadas locais (0..r).

    Devolve (anel da borda, preenchimento interno). O centro do arco é (r, r).
    """
    inner = r - b
    if r == 0:
        return "", ""
    ring = f"M0,{_n(r)} A{_n(r)},{_n(r)} 0 0 1 {_n(r)},0 L{_n(r)},{_n(b)}"
    if inner > 0:
        ring += f" A{_n(inner)},{_n(inner)} 0 0 0 {_n(b)},{_n(r)} Z"
        fill = f"M{_n(b)},{_n(r)} A{_n(inner)},{_n(inner)} 0 0 1 {_n(r)},{_n(b)} L{_n(r)},{_n(r)} Z"
    else:
        ring += f" L{_n(r)},{_n(r)} Z"
        fill = ""
    return ring, fill


_CORNER_TRANSFORM = {
    "topleft": "",
    "topright": "scale(-1,1)",
    "bottomleft": "scale(1,-1)",
    "bottomright": "scale(-1,-1)",
}


def _corner_transform(corner: str, x: float, y: float, r: int) -> str:
    """Posiciona a peça em [x, x+r] e espelha o canto superior esquerdo em torno do centro dela."""
    half = r / 2
    parts = (
        f"translate({_n(x + half)},{_n(y + half)})",
        _CORNER_TRANSFORM[corner],
        f"translate({_n(-half)},{_n(-half)})",
    )
    return " ".join(part for part in parts if part)


def _quarter_disc(r: int) -> str:
    """Forma cheia do canto superior esquerdo (para a máscara de blur)."""
    return f"M0,{r} A{r},{r} 0 0 1 {r},0 L{r},{r} Z" if r else ""


def corner_piece(
    svg: Svg,
    element_id: str,
    corner: str,
    x: float,
    y: float,
    r: int,
    b: int,
    fill: str,
    border: str,
    opacity: float,
    border_opacity: float = 1.0,
) -> None:
    """Canto `corner` (topleft, ...) de raio r e borda b, ocupando [x, x+r] x [y, y+r]."""
    ring, inner = _quarter(r, b)
    transform = _corner_transform(corner, x, y, r)
    parts = []
    if ring:
        parts.append(f'    <path d="{ring}" fill="{border}"{_opacity(border_opacity)} fill-rule="evenodd"/>\n')
    if inner:
        parts.append(f'    <path d="{inner}" fill="{fill}" fill-opacity="{_n(opacity)}"/>\n')
    svg.body.append(f'  <g id="{element_id}" transform="{transform}">\n{"".join(parts)}  </g>\n')


def edge_piece(
    svg: Svg,
    element_id: str,
    x: float,
    y: float,
    side: str,
    r: int,
    b: int,
    fill: str,
    border: str,
    opacity: float,
    border_opacity: float = 1.0,
) -> None:
    """Lado `side` de espessura r (borda b na face externa) e comprimento TILE."""
    horizontal = side in {"top", "bottom"}
    w, h = (TILE, r) if horizontal else (r, TILE)
    if side == "top":
        line, body = (x, y, w, b), (x, y + b, w, h - b)
    elif side == "bottom":
        line, body = (x, y + h - b, w, b), (x, y, w, h - b)
    elif side == "left":
        line, body = (x, y, b, h), (x + b, y, w - b, h)
    else:
        line, body = (x + w - b, y, b, h), (x, y, w - b, h)
    content = ""
    if b:
        lx, ly, lw, lh = (_n(value) for value in line)
        content += (
            f'    <rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="{border}"{_opacity(border_opacity)}/>\n'
        )
    if body[2] > 0 and body[3] > 0:
        content += (
            f'    <rect x="{_n(body[0])}" y="{_n(body[1])}" width="{_n(body[2])}" height="{_n(body[3])}" '
            f'fill="{fill}" fill-opacity="{_n(opacity)}"/>\n'
        )
    svg.piece(element_id, content)


def _grid_positions(x0: float, y0: float, corner: float) -> dict[str, tuple[float, float]]:
    xs = (x0, x0 + corner, x0 + corner + TILE)
    ys = (y0, y0 + corner, y0 + corner + TILE)
    return {name: (xs[i % 3], ys[i // 3]) for i, name in enumerate(PIECES)}


def render_frame(frame: FrameSpec, tokens: Tokens, mode: str, variant: str) -> str:
    """SVG completo de uma moldura para um modo e uma variante."""
    r = _int(tokens, frame.radius)
    b = _int(tokens, "geometry.border_width")
    pad = _int(tokens, "geometry.frame_padding")
    shadow = _int(tokens, "geometry.shadow_size")
    shadow_opacity = float(tokens.values["effects.shadow_opacity"])
    translucent = variant == "translucent"
    opacity = tokens.modes[mode].opacity[frame.surface] if translucent else 1.0
    fill = tokens.colors[frame.fill].hex
    border = tokens.colors[frame.border].hex
    shadow_color: Color = tokens.colors["color.shadow.base"]

    svg = Svg()
    gap = 8
    span = 2 * r + TILE
    # Moldura
    for name, (x, y) in _grid_positions(0, 0, r).items():
        if name == "center":
            svg.piece(
                name,
                f'    <rect x="{_n(x)}" y="{_n(y)}" width="{TILE}" height="{TILE}" fill="{fill}" '
                f'fill-opacity="{_n(opacity)}"/>\n',
            )
        elif name in SIDES:
            edge_piece(svg, name, x, y, name, r, b, fill, border, opacity)
        else:
            corner_piece(svg, name, name, x, y, r, b, fill, border, opacity)
    width, height = span, span
    # Máscara da região de blur (só onde há translucidez)
    if translucent:
        oy = span + gap
        for name, (x, y) in _grid_positions(0, oy, r).items():
            element = f"mask-{name}"
            if name == "center":
                svg.rect(element, x, y, TILE, TILE)
            elif name in SIDES:
                w, h = (TILE, r) if name in {"top", "bottom"} else (r, TILE)
                svg.rect(element, x, y, w, h)
            else:
                svg.body.append(
                    f'  <g id="{element}" transform="{_corner_transform(name, x, y, r)}">\n'
                    f'    <path d="{_quarter_disc(r)}" fill="#000000"/>\n  </g>\n'
                )
        height = oy + span
    # Sombra
    if shadow > 0:
        sx = width + gap
        _shadow(svg, sx, 0, shadow, shadow_color, shadow_opacity)
        width = sx + 2 * shadow + TILE
        height = max(height, 2 * shadow + TILE)
    # Margens do conteúdo e da sombra
    hx = width + gap
    for index, side in enumerate(SIDES):
        size = pad
        y = index * (max(pad, shadow, 1) + 2)
        w, h = (1, size) if side in {"top", "bottom"} else (size, 1)
        if size:
            svg.rect(f"hint-{side}-margin", hx, y, w, h)
        if shadow:
            sw, sh = (1, shadow) if side in {"top", "bottom"} else (shadow, 1)
            svg.rect(f"shadow-hint-{side}-margin", hx + max(pad, 1) + 2, y, sw, sh)
    width = hx + max(pad, 1) + 2 + max(shadow, 1)
    height = max(height, 4 * (max(pad, shadow, 1) + 2))

    header = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<!-- {tokens.name}: moldura {frame.file}, modo {tokens.modes[mode].title}, variante {variant}. "
        "Gerado pelo Matiz a partir dos tokens do tema. Não edite. -->\n"
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_n(width)}" height="{_n(height)}" '
        f'viewBox="0 0 {_n(width)} {_n(height)}">\n'
    )
    defs = f"  <defs>\n{''.join(svg.defs)}  </defs>\n" if svg.defs else ""
    return header + defs + "".join(svg.body) + "</svg>\n"


_SHADOW_STOPS = ((0.0, 1.0), (0.3, 0.45), (0.6, 0.14), (1.0, 0.0))


def _stops(color: Color, strength: float) -> str:
    return "".join(
        f'      <stop offset="{_n(offset)}" stop-color="{color.hex}" stop-opacity="{_n(strength * factor)}"/>\n'
        for offset, factor in _SHADOW_STOPS
    )


def _shadow(svg: Svg, x0: float, y0: float, s: int, color: Color, strength: float) -> None:
    """Sombra em nove peças ao redor de uma janela fictícia de TILE x TILE.

    A opacidade é máxima junto à borda da janela e cai até zero em `s` pixels.
    """
    positions = {name: (x0 + (0, s, s + TILE)[i % 3], y0 + (0, s, s + TILE)[i // 3]) for i, name in enumerate(PIECES)}
    inner_edge = {  # ponto da peça mais próximo da janela
        "topleft": (s, s),
        "topright": (0, s),
        "bottomleft": (s, 0),
        "bottomright": (0, 0),
    }
    for name, (x, y) in positions.items():
        element = f"shadow-{name}"
        if name == "center":
            continue
        gradient = f"gradient-{element}"
        if name in inner_edge:
            cx, cy = inner_edge[name]
            svg.defs.append(
                f'    <radialGradient id="{gradient}" gradientUnits="userSpaceOnUse" '
                f'cx="{_n(x + cx)}" cy="{_n(y + cy)}" r="{s}">\n{_stops(color, strength)}    </radialGradient>\n'
            )
            w, h = s, s
        else:
            w, h = (TILE, s) if name in {"top", "bottom"} else (s, TILE)
            start = {
                "top": (x, y + s, x, y),
                "bottom": (x, y, x, y + s),
                "left": (x + s, y, x, y),
                "right": (x, y, x + s, y),
            }[name]
            svg.defs.append(
                f'    <linearGradient id="{gradient}" gradientUnits="userSpaceOnUse" '
                f'x1="{_n(start[0])}" y1="{_n(start[1])}" x2="{_n(start[2])}" y2="{_n(start[3])}">\n'
                f"{_stops(color, strength)}    </linearGradient>\n"
            )
        svg.piece(
            element,
            f'    <rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" fill="url(#{gradient})"/>\n',
        )


def render_frameset(frameset: FrameSet, tokens: Tokens, mode: str) -> dict[str, str]:
    """Todos os arquivos de um conjunto de molduras, relativos ao diretório do modo."""
    base = frameset.output.format(id=tokens.id, mode=tokens.modes[mode].title)
    files: dict[str, str] = {}
    for frame in frameset.frames:
        for variant, prefix in VARIANTS.items():
            files[f"{base}/{prefix}{frame.file}"] = render_frame(frame, tokens, mode, variant)
    return files


def required_ids(variant: str) -> set[str]:
    """IDs que o Plasma precisa encontrar numa moldura."""
    ids = set(PIECES) | {f"hint-{side}-margin" for side in SIDES}
    if variant == "translucent":
        ids |= {f"mask-{piece}" for piece in PIECES}
    return ids
