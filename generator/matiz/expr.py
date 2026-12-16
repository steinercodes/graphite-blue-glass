"""Expressões de cor dos tokens.

Gramática:

    expr := HEX | ref | mix
    HEX  := "#" seis dígitos hexadecimais
    ref  := "{" caminho "}"           por exemplo {palette.obsidian}
    mix  := "mix(" expr "," expr "," número ")"

`mix(a, b, t)` interpola em sRGB: t = 0 devolve a, t = 1 devolve b.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from matiz.color import Color

PATH_PATTERN = r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*"

_TOKEN = re.compile(
    rf"""\s*(?:
        (?P<hex>\#[0-9a-fA-F]{{6}})
      | \{{(?P<ref>{PATH_PATTERN})\}}
      | (?P<number>\d+(?:\.\d+)?)
      | (?P<name>[a-z]+)
      | (?P<punct>[(),])
    )""",
    re.VERBOSE,
)


class ExprError(ValueError):
    """Expressão malformada."""


@dataclass(frozen=True)
class Literal:
    color: Color


@dataclass(frozen=True)
class Ref:
    path: str


@dataclass(frozen=True)
class Mix:
    a: Expr
    b: Expr
    amount: float


Expr = Literal | Ref | Mix


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    stripped = text.rstrip()
    while pos < len(stripped):
        match = _TOKEN.match(stripped, pos)
        if match is None or match.end() == pos:
            raise ExprError(f"trecho inesperado na posição {pos + 1}: {stripped[pos:]!r}")
        kind = match.lastgroup
        assert kind is not None
        tokens.append((kind, match.group(kind)))
        pos = match.end()
    return tokens


class _Parser:
    def __init__(self, text: str) -> None:
        self.text = text
        self.tokens = _tokenize(text)
        self.pos = 0

    def _next(self) -> tuple[str, str]:
        if self.pos >= len(self.tokens):
            raise ExprError("expressão incompleta")
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def _expect(self, value: str) -> None:
        kind, got = self._next()
        if kind != "punct" or got != value:
            raise ExprError(f"esperado {value!r}, encontrado {got!r}")

    def parse(self) -> Expr:
        expr = self._expr()
        if self.pos != len(self.tokens):
            raise ExprError(f"conteúdo extra após a expressão: {self.tokens[self.pos][1]!r}")
        return expr

    def _expr(self) -> Expr:
        kind, value = self._next()
        if kind == "hex":
            return Literal(Color.from_hex(value))
        if kind == "ref":
            return Ref(value)
        if kind == "name":
            if value != "mix":
                raise ExprError(f"função desconhecida {value!r}; só existe mix()")
            self._expect("(")
            a = self._expr()
            self._expect(",")
            b = self._expr()
            self._expect(",")
            num_kind, num = self._next()
            if num_kind != "number":
                raise ExprError(f"mix(): o terceiro argumento deve ser um número, não {num!r}")
            amount = float(num)
            if not 0.0 <= amount <= 1.0:
                raise ExprError(f"mix(): proporção {amount} fora de 0..1")
            self._expect(")")
            return Mix(a, b, amount)
        raise ExprError(f"início de expressão inválido: {value!r}")


def parse(text: str) -> Expr:
    """Converte o texto em árvore de expressão ou levanta `ExprError`."""
    if not isinstance(text, str) or not text.strip():
        raise ExprError("expressão vazia")
    return _Parser(text).parse()


def references(expr: Expr) -> set[str]:
    """Caminhos referenciados diretamente pela expressão."""
    if isinstance(expr, Literal):
        return set()
    if isinstance(expr, Ref):
        return {expr.path}
    return references(expr.a) | references(expr.b)


def evaluate(expr: Expr, lookup: Callable[[str], Color]) -> Color:
    """Avalia a expressão usando `lookup` para resolver referências."""
    if isinstance(expr, Literal):
        return expr.color
    if isinstance(expr, Ref):
        return lookup(expr.path)
    return evaluate(expr.a, lookup).mix(evaluate(expr.b, lookup), expr.amount)
