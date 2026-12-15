"""Erros do instalador."""

from __future__ import annotations

from gbg.errors import GbgError


class InstallError(GbgError):
    """Operação recusada ou falhou. A mensagem diz o que foi (ou não) alterado."""
