"""Cores sRGB de 8 bits, contraste WCAG 2.x e composição alfa.

Todas as operações são determinísticas: arredondamento "meio para cima",
sem depender do arredondamento bancário de `round()`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from matiz.i18n import _

_HEX = re.compile(r"#([0-9a-fA-F]{6})")


def _round_channel(value: float) -> int:
    return max(0, min(255, int(value + 0.5)))


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


@dataclass(frozen=True)
class Color:
    """Cor opaca em sRGB, canais de 0 a 255."""

    r: int
    g: int
    b: int

    def __post_init__(self) -> None:
        for name, value in (("r", self.r), ("g", self.g), ("b", self.b)):
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 255:
                raise ValueError(_("canal {channel} fora de 0..255: {value!r}").format(channel=name, value=value))

    @classmethod
    def from_hex(cls, text: str) -> Color:
        match = _HEX.fullmatch(text)
        if match is None:
            raise ValueError(_("cor inválida {text!r}: use o formato #RRGGBB").format(text=text))
        value = match.group(1)
        return cls(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))

    @property
    def hex(self) -> str:
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"

    @property
    def kde_rgb(self) -> str:
        """Formato usado por arquivos KConfig: `R,G,B`."""
        return f"{self.r},{self.g},{self.b}"

    @property
    def luminance(self) -> float:
        """Luminância relativa (WCAG 2.x)."""
        return 0.2126 * _linear(self.r) + 0.7152 * _linear(self.g) + 0.0722 * _linear(self.b)

    def mix(self, other: Color, amount: float) -> Color:
        """Interpola em sRGB: `amount` 0 devolve `self`, 1 devolve `other`."""
        if not 0.0 <= amount <= 1.0:
            raise ValueError(_("proporção de mistura fora de 0..1: {amount!r}").format(amount=amount))
        return Color(
            _round_channel(self.r + (other.r - self.r) * amount),
            _round_channel(self.g + (other.g - self.g) * amount),
            _round_channel(self.b + (other.b - self.b) * amount),
        )

    def over(self, backdrop: Color, opacity: float) -> Color:
        """Compõe esta cor com `opacity` sobre `backdrop` (operador "over")."""
        if not 0.0 <= opacity <= 1.0:
            raise ValueError(_("opacidade fora de 0..1: {opacity!r}").format(opacity=opacity))
        return backdrop.mix(self, opacity)


WHITE = Color(255, 255, 255)
BLACK = Color(0, 0, 0)


def contrast_ratio(a: Color, b: Color) -> float:
    """Razão de contraste WCAG 2.x entre duas cores opacas (1 a 21)."""
    high, low = sorted((a.luminance, b.luminance), reverse=True)
    return (high + 0.05) / (low + 0.05)
