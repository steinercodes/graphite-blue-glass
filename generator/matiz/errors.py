"""Erros do gerador.

Problemas de validação são acumulados como `Issue` e reportados juntos, para que
o usuário corrija todos de uma vez em vez de um por execução.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Issue:
    """Um problema localizado: `where` identifica token, arquivo ou linha."""

    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.where}: {self.message}"


class MatizError(Exception):
    """Erro base do projeto."""


class ValidationError(MatizError):
    """Um ou mais problemas impediram a operação."""

    def __init__(self, issues: Iterable[Issue]) -> None:
        self.issues: tuple[Issue, ...] = tuple(sorted(set(issues)))
        if not self.issues:
            raise ValueError("ValidationError exige ao menos um Issue")
        summary = "\n".join(f"  - {issue}" for issue in self.issues)
        super().__init__(f"{len(self.issues)} problema(s):\n{summary}")


class UnsafePathError(MatizError):
    """Caminho recusado por estar fora dos destinos permitidos."""
