"""Escrita segura: validação de destinos e gravação atômica."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Mapping
from pathlib import Path, PurePosixPath

from matiz.errors import UnsafePathError
from matiz.i18n import _

# Diretórios do repositório que só contêm fontes: o gerador nunca escreve neles.
SOURCE_DIRS = ("themes", "src", "generator", "docs", "tests", "editor", "scripts", ".git")

_SYSTEM_DIRS = (
    "/bin",
    "/boot",
    "/dev",
    "/etc",
    "/lib",
    "/lib64",
    "/opt",
    "/proc",
    "/root",
    "/run",
    "/sbin",
    "/srv",
    "/sys",
    "/usr",
    "/var",
)


def _user_protected_dirs(env: Mapping[str, str]) -> list[Path]:
    home = Path(env.get("HOME", str(Path.home())))
    dirs = [home / ".config", home / ".local"]
    for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        if env.get(var):
            dirs.append(Path(env[var]))
    return dirs


def check_output_dir(out: Path, repo_root: Path, env: Mapping[str, str] | None = None) -> Path:
    """Valida o diretório de saída do gerador e devolve seu caminho canônico.

    Recusa o próprio repositório e suas pastas de fonte, a pasta pessoal e seus
    ancestrais, pastas de configuração/dados do usuário e pastas do sistema. Isso
    impede que um build seja usado, por engano, como instalação.
    """
    env = os.environ if env is None else env
    target = out.expanduser().resolve()
    root = repo_root.resolve()
    home = Path(env.get("HOME", str(Path.home()))).resolve()

    if target == root or root.is_relative_to(target):
        raise UnsafePathError(_("{target}: não pode ser o repositório nem um ancestral dele").format(target=target))
    for name in SOURCE_DIRS:
        if target.is_relative_to(root / name):
            raise UnsafePathError(
                _("{target}: {folder}/ contém fontes; use build/ ou outro diretório").format(target=target, folder=name)
            )
    if target == home or home.is_relative_to(target):
        raise UnsafePathError(_("{target}: não pode ser a pasta pessoal nem um ancestral dela").format(target=target))
    for protected in _user_protected_dirs(env):
        if target.is_relative_to(protected.resolve()):
            raise UnsafePathError(
                _("{target}: dentro de {protected}; o gerador não instala nada").format(
                    target=target, protected=protected
                )
            )
    for system in _SYSTEM_DIRS:
        if target.is_relative_to(system):
            raise UnsafePathError(
                _("{target}: dentro de {system}; pasta do sistema").format(target=target, system=system)
            )
    return target


def safe_relative(path: str) -> PurePosixPath:
    """Valida um caminho relativo declarado em configuração (sem `..`, sem absoluto)."""
    candidate = PurePosixPath(path)
    if not path or candidate.is_absolute() or any(part in {"..", ""} for part in candidate.parts):
        raise UnsafePathError(_("caminho relativo inválido: {path!r}").format(path=path))
    if str(candidate) != path:
        raise UnsafePathError(
            _("caminho não normalizado: {path!r} (esperado {expected!r})").format(path=path, expected=str(candidate))
        )
    return candidate


def join_inside(base: Path, relative: PurePosixPath) -> Path:
    """Junta `relative` a `base` e confirma que o resultado continua dentro de `base`."""
    result = (base / relative).resolve()
    if not result.is_relative_to(base.resolve()):
        raise UnsafePathError(_("{relative}: escaparia de {base}").format(relative=relative, base=base))
    return result


def atomic_write(path: Path, data: bytes, mode: int = 0o644) -> None:
    """Grava `data` em `path` de forma atômica (temporário no mesmo diretório + rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        tmp.chmod(mode)
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
