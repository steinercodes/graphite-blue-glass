"""Erros do instalador."""

from __future__ import annotations

from matiz.errors import MatizError


class InstallError(MatizError):
    """Operação recusada ou falhou. A mensagem diz o que foi (ou não) alterado."""
