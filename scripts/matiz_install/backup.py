"""Backups verificáveis de arquivos do usuário.

Cada backup é uma pasta em $XDG_STATE_HOME/graphite-blue-glass/backups/<id>/ com
`backup.json` (sha256, permissões e se o arquivo existia) e as cópias. A pasta é
montada num diretório temporário e só ganha o nome final depois de verificada:
um backup existe inteiro ou não existe.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from matiz.errors import UnsafePathError
from matiz.fsutil import atomic_write, safe_relative
from matiz.i18n import _
from matiz_install.errors import InstallError
from matiz_install.paths import Location, Roots

SCHEMA = 1
INDEX = "backup.json"
# Aparência e layout do Plasma, de KWin e dos aplicativos prioritários.
CONFIG_FILES = (
    "kdeglobals",
    "plasmarc",
    "plasmashellrc",
    "plasma-org.kde.plasma.desktop-appletsrc",
    "kwinrc",
    "kwinrulesrc",
    "kglobalshortcutsrc",
    "kcminputrc",
    "ksplashrc",
    "kscreenlockerrc",
    "breezerc",
    "konsolerc",
    "dolphinrc",
)
# Data e hora UTC com microssegundos: a ordem alfabética é a ordem cronológica.
_ID = re.compile(r"\d{8}-\d{6}-\d{6}")


@dataclass(frozen=True)
class Entry:
    location: Location
    present: bool
    sha256: str | None = None
    mode: int | None = None


@dataclass(frozen=True)
class Backup:
    id: str
    created: str
    reason: str
    entries: tuple[Entry, ...]
    directory: Path

    def copy_of(self, entry: Entry) -> Path:
        return self.directory / entry.location.root / entry.location.path

    def entry(self, location: Location) -> Entry | None:
        return next((entry for entry in self.entries if entry.location == location), None)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def backups_dir(roots: Roots) -> Path:
    return roots.state / "backups"


def config_locations() -> list[Location]:
    return [Location("config", name) for name in CONFIG_FILES]


def create_backup(roots: Roots, locations: Iterable[Location], reason: str, now: datetime | None = None) -> Backup:
    now = now or datetime.now(UTC)
    parent = backups_dir(roots)
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    while (parent / f"{now:%Y%m%d-%H%M%S-%f}").exists():
        now += timedelta(microseconds=1)
    backup_id = f"{now:%Y%m%d-%H%M%S-%f}"
    staging = parent / f".tmp-{backup_id}"
    staging.mkdir(mode=0o700)
    try:
        entries = [_copy_in(roots, location, staging) for location in sorted(set(locations))]
        index = {
            "schema": SCHEMA,
            "id": backup_id,
            "created": now.isoformat(timespec="seconds"),
            "reason": reason,
            "entries": [
                {
                    "root": e.location.root,
                    "path": e.location.path,
                    "present": e.present,
                    "sha256": e.sha256,
                    "mode": e.mode,
                }
                for e in entries
            ],
        }
        atomic_write(staging / INDEX, (json.dumps(index, indent=2, ensure_ascii=False) + "\n").encode(), mode=0o600)
        final = parent / backup_id
        staging.rename(final)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return load_backup(roots, backup_id)


def _copy_in(roots: Roots, location: Location, staging: Path) -> Entry:
    source = roots.locate(location)
    if not source.exists():
        return Entry(location, present=False)
    data = source.read_bytes()
    target = staging / location.root / location.path
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return Entry(location, present=True, sha256=sha256(data), mode=stat.S_IMODE(source.stat().st_mode))


def _entry(raw: Any, where: str) -> Entry:
    if not isinstance(raw, dict) or not isinstance(raw.get("present"), bool):
        raise InstallError(_("{where}: entrada inválida").format(where=where))
    root, path = raw.get("root"), raw.get("path")
    if root not in {"config", "data", "home"} or not isinstance(path, str):
        raise InstallError(_("{where}: caminho inválido").format(where=where))
    try:
        safe_relative(path)
    except UnsafePathError as exc:
        raise InstallError(f"{where}: {exc}") from None
    if not raw["present"]:
        return Entry(Location(root, path), present=False)
    digest, mode = raw.get("sha256"), raw.get("mode")
    if not isinstance(digest, str) or not isinstance(mode, int) or not 0 <= mode <= 0o7777:
        raise InstallError(_("{where}: sha256 ou permissões inválidos para {path}").format(where=where, path=path))
    return Entry(Location(root, path), present=True, sha256=digest, mode=mode)


def load_backup(roots: Roots, backup_id: str) -> Backup:
    """Lê e verifica um backup inteiro. Qualquer divergência recusa o backup."""
    if not _ID.fullmatch(backup_id):
        raise InstallError(_("identificador de backup inválido: {id!r}").format(id=backup_id))
    directory = backups_dir(roots) / backup_id
    index_path = directory / INDEX
    if not index_path.is_file():
        raise InstallError(_("backup {id} não encontrado em {folder}").format(id=backup_id, folder=backups_dir(roots)))
    try:
        raw = json.loads(index_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InstallError(_("backup {id}: índice ilegível ({error})").format(id=backup_id, error=exc)) from None
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA or raw.get("id") != backup_id:
        raise InstallError(_("backup {id}: índice de versão desconhecida").format(id=backup_id))
    if not isinstance(raw.get("entries"), list):
        raise InstallError(_("backup {id}: índice sem entradas").format(id=backup_id))
    backup = Backup(
        id=backup_id,
        created=str(raw.get("created", "")),
        reason=str(raw.get("reason", "")),
        entries=tuple(_entry(item, _("backup {id}").format(id=backup_id)) for item in raw["entries"]),
        directory=directory,
    )
    for entry in backup.entries:
        if not entry.present:
            continue
        copy = backup.copy_of(entry)
        if copy.is_symlink() or not copy.is_file() or sha256(copy.read_bytes()) != entry.sha256:
            raise InstallError(
                _("backup {id}: cópia de {path} ausente ou corrompida").format(id=backup_id, path=entry.location.path)
            )
    return backup


def list_backups(roots: Roots) -> list[tuple[str, Backup | InstallError]]:
    """Todos os backups, do mais antigo ao mais recente, com o erro no lugar dos inválidos."""
    parent = backups_dir(roots)
    if not parent.is_dir():
        return []
    result: list[tuple[str, Backup | InstallError]] = []
    for path in sorted(parent.iterdir()):
        if not _ID.fullmatch(path.name):
            continue
        try:
            result.append((path.name, load_backup(roots, path.name)))
        except InstallError as exc:
            result.append((path.name, exc))
    return result


def current_matches(roots: Roots, entry: Entry) -> bool:
    """O arquivo atual é idêntico ao do backup (inclusive na ausência)?"""
    target = roots.locate(entry.location)
    if not entry.present:
        return not target.exists()
    return target.exists() and sha256(target.read_bytes()) == entry.sha256


def restore_entry(roots: Roots, backup: Backup, entry: Entry) -> None:
    target = roots.locate(entry.location)
    if entry.present:
        assert entry.mode is not None
        atomic_write(target, backup.copy_of(entry).read_bytes(), mode=entry.mode)
    else:
        target.unlink(missing_ok=True)
