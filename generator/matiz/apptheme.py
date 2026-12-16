"""Tema de aplicativo próprio (`[[apptheme]]`): um JSON por modo com cores, opacidades,
medidas, fontes e símbolos, lido em tempo de execução pelo Vitral (ADR 0014).

Os valores são os resolvidos dos tokens do modo; os símbolos vêm dos arquivos de
`[[glyph]]` listados (os do tema de ícones e os da interface do app). Um id repetido
entre os arquivos é erro.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from matiz.errors import Issue, ValidationError
from matiz.fsutil import safe_relative
from matiz.i18n import _
from matiz.icons import parse_glyphs
from matiz.tokens import Tokens, read_toml

GEOMETRY = (
    "radius_small",
    "radius_medium",
    "radius_large",
    "radius_window",
    "border_width",
    "spacing_unit",
    "control_height",
    "titlebar_height",
    "card_padding",
)
TYPOGRAPHY = ("ui_family", "mono_family", "ui_size_pt", "small_size_pt", "mono_size_pt", "title_weight")
# Versão do formato do JSON: o Vitral recusa um arquivo de outra versão em vez de ler errado.
FORMAT = 1


@dataclass(frozen=True)
class AppTheme:
    id: str
    output: str
    glyphs: dict[str, str]


def load_app_themes(src_dir: Path, entries: list[dict[str, object]]) -> list[AppTheme]:
    """Lê `[[apptheme]]` de components.toml e os arquivos de símbolos de cada um."""
    issues: list[Issue] = []
    result: list[AppTheme] = []
    for index, entry in enumerate(entries):
        where = f"components.toml apptheme[{index}]"
        raw_files = entry.get("glyphs")
        files = [f for f in raw_files if isinstance(f, str)] if isinstance(raw_files, list) else []
        if set(entry) != {"id", "glyphs", "output"} or not files or files != raw_files:
            issues.append(Issue(where, _("precisa exatamente de id, glyphs (lista de arquivos) e output")))
            continue
        if not isinstance(entry["id"], str) or not isinstance(entry["output"], str):
            issues.append(Issue(where, _("id e output devem ser texto")))
            continue
        glyphs: dict[str, str] = {}
        for name in files:
            source = f"src/{name}"
            found = parse_glyphs(read_toml(src_dir / safe_relative(name)).get("glyph", []), source, issues)
            issues.extend(
                Issue(source, _("símbolo {glyph!r} já definido em outro arquivo").format(glyph=g))
                for g in sorted(set(found) & set(glyphs))
            )
            glyphs.update(found)
        result.append(AppTheme(entry["id"], entry["output"], glyphs))
    if issues:
        raise ValidationError(issues)
    return result


def theme_data(theme: AppTheme, tokens: Tokens, mode: str) -> dict[str, object]:
    ns = tokens.namespace(mode)
    opacity = {
        key.removeprefix("mode.opacity."): float(value)  # type: ignore[arg-type]
        for key, value in ns.items()
        if key.startswith("mode.opacity.")
    }
    return {
        "format": FORMAT,
        "mode": mode,
        "blur": bool(ns["mode.blur"]),
        "colors": {path: color.hex for path, color in sorted(tokens.colors.items())},
        "opacity": dict(sorted(opacity.items())),
        "geometry": {key: int(ns[f"geometry.{key}"]) for key in GEOMETRY},  # type: ignore[call-overload]
        "typography": {key: ns[f"typography.{key}"] for key in TYPOGRAPHY},
        "glyphs": dict(sorted(theme.glyphs.items())),
    }


def render_app_theme(theme: AppTheme, tokens: Tokens, mode: str) -> dict[str, str]:
    """{caminho relativo ao modo: JSON}. Ordem e formatação fixas: o build é idempotente."""
    text = json.dumps(theme_data(theme, tokens, mode), ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    return {theme.output: text}
