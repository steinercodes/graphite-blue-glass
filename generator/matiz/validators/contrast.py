"""Verificação das regras `[[contrast]]` dos tokens, por modo.

Em superfícies translúcidas, o fundo real depende do wallpaper. A regra é
avaliada com a superfície composta sobre preto e sobre branco, e vale o pior
resultado. O blur suaviza detalhes do wallpaper, mas não muda seu brilho médio,
então o branco é um limite realista, não um exagero.
"""

from __future__ import annotations

from dataclasses import dataclass

from matiz.color import BLACK, WHITE, Color, contrast_ratio
from matiz.errors import Issue
from matiz.i18n import _
from matiz.tokens import ContrastRule, Tokens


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
                values = {
                    "ratio": f"{result.ratio:.2f}",
                    "minimum": f"{result.rule.minimum:g}",
                    "background": result.worst_background.hex,
                    "surface": result.rule.surface,
                    "opacity": f"{result.opacity:.2f}",
                }
                if result.opacity < 1:
                    message = _(
                        "{ratio}:1, mínimo {minimum}:1 (fundo efetivo {background}, superfície {surface} a {opacity})"
                    ).format(**values)
                else:
                    message = _("{ratio}:1, mínimo {minimum}:1 (fundo efetivo {background})").format(**values)
                where = _("contraste[{mode}] {label}").format(mode=mode, label=_(result.rule.label))
                issues.append(Issue(where, message))
    return issues


LEVEL_STEP = 0.01


def max_safe_glass_level(tokens: Tokens) -> float | None:
    """Maior nível de Glass, em passos de 0,01 a partir de `level_min`, em que todas
    as regras passam. Todos os níveis entre `level_min` e o resultado também passam.
    Devolve None se nem `level_min` passa.
    """
    glass = tokens.modes["glass"]
    assert glass.level_min is not None and glass.level_max is not None
    steps = round((glass.level_max - glass.level_min) / LEVEL_STEP)
    best: float | None = None
    for index in range(steps + 1):
        level = min(max(round(glass.level_min + index * LEVEL_STEP, 2), glass.level_min), glass.level_max)
        candidate = tokens.with_glass_level(level)
        if any(not result.passed for result in evaluate(candidate, "glass")):
            break
        best = level
    return best
