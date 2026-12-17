"""Os controles rápidos da página Aparência das Configurações (ADR 0020), sem a interface.

A cor de destaque é uma cor da paleta: os papéis que a usam (acento, foco, seleção) apontam para
ela, e trocar o destaque troca a referência em todos de uma vez. Assim o Brasa, derivado do
Obsidiana com outra paleta, funciona igual.
"""

from __future__ import annotations

import colorsys
import re
from typing import Any

from matiz.i18n import _
from matiz.tokens import Tokens
from matiz_editor.session import EditorError, Session

ACCENT = "color.accent.base"
# Os papéis que seguem a cor de destaque, nos dois temas do repositório.
ACCENT_PATHS = (
    "color.accent.base",
    "color.accent.text",
    "color.accent.deep",
    "color.accent.hover",
    "color.state.focus",
    "color.selection.background",
)
PALETTE_REF = re.compile(r"^\{palette\.([a-z0-9_]+)\}$")
# Cores da paleta oferecidas como destaque: vivas o bastante para marcar foco e seleção
# (saturação e brilho no HSV), o que deixa de fora fundos, bordas, textos e tons pastel.
MIN_SATURATION = 0.35
MIN_VALUE = 0.6


def palette_ref(name: str) -> str:
    return "{palette." + name + "}"


def current_accent(session: Session) -> str | None:
    """O nome da cor da paleta usada como destaque; None se o destaque não é uma cor da paleta."""
    value = session.value(ACCENT)
    match = PALETTE_REF.match(value) if isinstance(value, str) else None
    return match.group(1) if match else None


def accent_choices(tokens: Tokens) -> list[dict[str, str]]:
    """As cores vivas da paleta, na ordem do matiz (do vermelho ao violeta), com o hex de cada uma."""
    found = []
    for path, color in tokens.colors.items():
        if not path.startswith("palette."):
            continue
        hue, saturation, value = colorsys.rgb_to_hsv(*(int(color.hex[i : i + 2], 16) / 255 for i in (1, 3, 5)))
        if saturation >= MIN_SATURATION and value >= MIN_VALUE:
            found.append((hue, path.removeprefix("palette."), color.hex))
    return [{"name": name, "hex": hex_} for _hue, name, hex_ in sorted(found)]


def usable_accents(session: Session, choices: list[dict[str, str]]) -> list[dict[str, str]]:
    """As escolhas com que todas as regras de contraste continuam valendo (cada uma, uns 30 ms)."""
    if current_accent(session) is None:
        return []
    return [c for c in choices if session.report(accent_changes(session, c["name"])).valid]


def accent_changes(session: Session, name: str) -> dict[str, Any]:
    """Os tokens que mudam para `name` virar a cor de destaque (vazio se já é)."""
    old = current_accent(session)
    if old is None:
        raise EditorError(
            _("A cor de destaque foi editada à mão ({path}); troque-a no editor do tema.").format(path=ACCENT)
        )
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise EditorError(_("cor da paleta inválida: {name!r}").format(name=name))
    changes: dict[str, Any] = {}
    if name == old:
        return changes
    for path in ACCENT_PATHS:
        value = session.value(path)
        if isinstance(value, str) and palette_ref(old) in value:
            changes[path] = value.replace(palette_ref(old), palette_ref(name))
    return changes
