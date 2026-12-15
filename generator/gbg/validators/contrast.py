"""Verificação das regras `[[contrast]]` dos tokens, por modo.

Em superfícies translúcidas, o fundo real depende do wallpaper. A regra é
avaliada com a superfície composta sobre preto e sobre branco, e vale o pior
resultado. O blur suaviza detalhes do wallpaper, mas não muda seu brilho médio,
então o branco é um limite realista, não um exagero.
"""

from __future__ import annotations

from dataclasses import dataclass

from gbg.color import BLACK, WHITE, Color, contrast_ratio
from gbg.errors import Issue
from gbg.tokens import ContrastRule, Tokens


@dataclass(frozen=True)
class ContrastResult:
    rule: ContrastRule
    mode: str
    ratio: float
    opacity: float
    worst_background: Color

    @property
    def passed(self) -> bool:
        return self.ratio + 1e-9 >= self.rule.minimum


def effective_backgrounds(background: Color, opacity: float) -> tuple[Color, ...]:
    """Fundos possíveis de uma superfície com `opacity` sobre um wallpaper qualquer."""
    if opacity >= 1.0:
        return (background,)
    return (background.over(BLACK, opacity), background.over(WHITE, opacity))


def evaluate(tokens: Tokens, mode: str) -> list[ContrastResult]:
    current = tokens.modes[mode]
    results: list[ContrastResult] = []
    for rule in tokens.contrast:
        fg = tokens.colors[rule.fg]
        bg = tokens.colors[rule.bg]
        opacity = current.opacity[rule.surface] if rule.surface else 1.0
        candidates = [(contrast_ratio(fg, c), c) for c in effective_backgrounds(bg, opacity)]
        ratio, worst = min(candidates, key=lambda pair: pair[0])
        results.append(ContrastResult(rule=rule, mode=mode, ratio=ratio, opacity=opacity, worst_background=worst))
    return results


def check(tokens: Tokens) -> list[Issue]:
    """Problemas de contraste em todos os modos."""
    issues: list[Issue] = []
    for mode in sorted(tokens.modes):
        for result in evaluate(tokens, mode):
            if not result.passed:
                surface = f", superfície {result.rule.surface} a {result.opacity:.2f}" if result.opacity < 1 else ""
                issues.append(
                    Issue(
                        f"contraste[{mode}] {result.rule.label}",
                        f"{result.ratio:.2f}:1, mínimo {result.rule.minimum:g}:1 "
                        f"(fundo efetivo {result.worst_background.hex}{surface})",
                    )
                )
    return issues
