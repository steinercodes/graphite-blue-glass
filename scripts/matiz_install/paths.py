"""Pastas do usuário (XDG) e resolução segura dos arquivos que o instalador toca."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from matiz.errors import UnsafePathError
from matiz.fsutil import join_inside, safe_relative
from matiz.i18n import _
from matiz_install.errors import InstallError

# Pasta do registro e dos backups em $XDG_STATE_HOME. Mantém o nome de antes do Matiz: os pontos de
# retorno já gravados ficam onde estão (ADR 0017).
APP = "graphite-blue-glass"


@dataclass(frozen=True, order=True)
class Location:
    """Arquivo do usuário relativo a uma raiz.

    Raízes: `config` ($XDG_CONFIG_HOME), `data` ($XDG_DATA_HOME) ou `home` ($HOME).
    """

    root: str
    path: str

    def __str__(self) -> str:
        return f"{self.root}:{self.path}"


@dataclass(frozen=True)
class Roots:
    home: Path
    config: Path
    data: Path
    state: Path

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Roots:
        env = os.environ if env is None else env
        home_text = env.get("HOME", "")
        home = Path(home_text)
        if not home_text or not home.is_absolute() or not home.is_dir():
            raise InstallError(_("HOME inválido: {value!r}").format(value=home_text))

        def xdg(variable: str, default: str) -> Path:
            value = env.get(variable, "")
            # A especificação XDG manda ignorar valores que não sejam absolutos.
            return Path(value) if value and Path(value).is_absolute() else home / default

        return cls(
            home=home.resolve(),
            config=xdg("XDG_CONFIG_HOME", ".config").resolve(),
            data=xdg("XDG_DATA_HOME", ".local/share").resolve(),
            state=(xdg("XDG_STATE_HOME", ".local/state") / APP).resolve(),
        )

    def base(self, root: str) -> Path:
        if root == "config":
            return self.config
        if root == "data":
            return self.data
        if root == "home":
            return self.home
        raise InstallError(_("raiz desconhecida: {root!r}").format(root=root))

    def locate(self, location: Location) -> Path:
        """Caminho do arquivo. Recusa `..`, links simbólicos e tudo que escape da raiz."""
        base = self.base(location.root)
        try:
            relative = safe_relative(location.path)
            target = base / relative
            if target.is_symlink():
                raise InstallError(
                    _("{path}: é um link simbólico; o instalador não altera nem segue links").format(path=target)
                )
            join_inside(base, relative)
        except UnsafePathError as exc:
            raise InstallError(str(exc)) from None
        if target.exists() and not target.is_file():
            raise InstallError(_("{path}: existe e não é um arquivo comum").format(path=target))
        return target

    def display(self, location: Location) -> str:
        """Caminho legível, com `~` no lugar da pasta pessoal."""
        path = self.base(location.root) / location.path
        if not path.is_relative_to(self.home):
            return str(path)
        relative = path.relative_to(self.home)
        return "~" if relative == Path() else f"~/{relative}"
