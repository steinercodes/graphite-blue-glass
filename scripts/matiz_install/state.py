"""Registro da instalação ($XDG_STATE_HOME/graphite-blue-glass/installed.json) e trava de execução."""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, fields
from typing import Any

from matiz.fsutil import atomic_write
from matiz.i18n import _
from matiz.themes import SLUG
from matiz_install.errors import InstallError
from matiz_install.paths import Roots

STATE_FILE = "installed.json"
# Versão gravada. 2 (2026-12-16): campos desconhecidos são recusados. Um código que só lê
# o 1 recusa o 2 em vez de regravar o registro sem os campos que não conhece (o que
# apagaria, por exemplo, o ponto de retorno do `vitral apply`).
SCHEMA = 2
READABLE_SCHEMAS = (1, 2)
IN_PROGRESS = "em-andamento"
INSTALLED = "instalado"
MODES = ("glass", "solid")


@dataclass
class Previous:
    """O que estava aplicado antes da primeira instalação; usado pelo uninstall."""

    color_scheme: str | None
    desktop_theme: str
    konsole_profile: str | None


@dataclass
class State:
    status: str
    mode: str
    components: list[str]
    previous: Previous
    # Arquivos instalados, relativos a $XDG_DATA_HOME, com o sha256 gravado.
    files: dict[str, str] = field(default_factory=dict)
    # Pastas criadas pelo instalador: só elas podem ser removidas, e só se vazias.
    created_dirs: list[str] = field(default_factory=list)
    # Arquivos preexistentes que o instalador substituiu, com o id do backup que guarda o original.
    replaced: dict[str, str] = field(default_factory=dict)
    backups: list[str] = field(default_factory=list)
    # Backup feito antes de aplicar o layout pela primeira vez: o ponto de retorno dos painéis.
    layout: str | None = None
    # Fontes globais antes de `fonts apply` ("Grupo/chave" -> valor; None = chave ausente). None = não aplicadas.
    fonts: dict[str, str | None] | None = None
    # Decoração antes de `decoration apply` ("arquivo/grupo/chave" -> valor; None = chave ausente).
    decoration: dict[str, str | None] | None = None
    # Ajustes do Dolphin antes de `dolphin apply`, no mesmo formato.
    dolphin: dict[str, str | None] | None = None
    # Estilo dos aplicativos e ícones antes de `style apply`, no mesmo formato.
    style: dict[str, str | None] | None = None
    # Gerenciador de arquivos padrão antes de `vitral apply`, no mesmo formato.
    vitral: dict[str, str | None] | None = None
    # Tela de abertura antes de `splash apply`, no mesmo formato.
    splash: dict[str, str | None] | None = None
    # Papel de parede antes de `wallpaper apply`: "desktop/<id>/plugin" e "desktop/<id>/image" de cada
    # área de trabalho, e a imagem da tela de bloqueio (matiz_install.identity).
    wallpaper: dict[str, str | None] | None = None
    # Cursores antes de `cursors apply` ("kcminputrc/Mouse/cursorTheme"; None = o padrão do Plasma).
    cursors: dict[str, str | None] | None = None
    # Tema instalado: a pasta dele em themes/ (ADR 0018). None = registro anterior aos temas, com o
    # Graphite Blue de antes; o próximo `install` o troca e grava o tema.
    theme: str | None = None


def _fail(roots: Roots, detail: str) -> InstallError:
    return InstallError(
        _("{path}: registro inválido ({detail}); nada foi alterado").format(
            path=roots.state / STATE_FILE, detail=detail
        )
    )


def _str_or_none(value: Any) -> bool:
    return value is None or isinstance(value, str)


def _settings_or_none(value: Any) -> bool:
    """Valores anteriores de configurações: None ou {nome: valor ou None}."""
    return value is None or (
        isinstance(value, dict) and all(isinstance(k, str) and _str_or_none(v) for k, v in value.items())
    )


def _parse(roots: Roots, data: Any) -> State:
    if not isinstance(data, dict) or data.get("schema") not in READABLE_SCHEMAS:
        raise _fail(roots, _("versão desconhecida; foi gravado por uma versão mais nova do instalador?"))
    unknown = sorted(set(data) - {"schema", *(f.name for f in fields(State))})
    if unknown:
        raise _fail(
            roots,
            _("campos desconhecidos: {fields}; foi gravado por uma versão mais nova?").format(
                fields=", ".join(unknown)
            ),
        )
    previous = data.get("previous")
    checks = {
        "status": data.get("status") in {IN_PROGRESS, INSTALLED},
        "mode": data.get("mode") in MODES,
        "components": isinstance(data.get("components"), list)
        and all(isinstance(item, str) for item in data["components"]),
        "previous": isinstance(previous, dict)
        and _str_or_none(previous.get("color_scheme"))
        and isinstance(previous.get("desktop_theme"), str)
        and _str_or_none(previous.get("konsole_profile")),
        "files": isinstance(data.get("files"), dict)
        and all(isinstance(k, str) and isinstance(v, str) for k, v in data["files"].items()),
        "created_dirs": isinstance(data.get("created_dirs"), list)
        and all(isinstance(item, str) for item in data["created_dirs"]),
        "replaced": isinstance(data.get("replaced"), dict)
        and all(isinstance(k, str) and isinstance(v, str) for k, v in data["replaced"].items()),
        "backups": isinstance(data.get("backups"), list) and all(isinstance(item, str) for item in data["backups"]),
        # Ausente em registros anteriores ao layout (2026-12-15).
        "layout": _str_or_none(data.get("layout")),
        # Ausentes em registros anteriores às fontes globais e à decoração (2026-12-15).
        "fonts": _settings_or_none(data.get("fonts")),
        "decoration": _settings_or_none(data.get("decoration")),
        "dolphin": _settings_or_none(data.get("dolphin")),
        "style": _settings_or_none(data.get("style")),
        # Ausente em registros anteriores ao `vitral apply` (2026-12-15).
        "vitral": _settings_or_none(data.get("vitral")),
        # Ausentes em registros anteriores ao papel de parede e aos cursores (2026-12-16).
        "wallpaper": _settings_or_none(data.get("wallpaper")),
        "cursors": _settings_or_none(data.get("cursors")),
        # Ausente em registros anteriores à tela de abertura (2026-12-16).
        "splash": _settings_or_none(data.get("splash")),
        # Ausente em registros anteriores aos temas (2026-12-16). Vira caminho no build: só nomes de tema.
        "theme": data.get("theme") is None or (isinstance(data["theme"], str) and bool(SLUG.fullmatch(data["theme"]))),
    }
    invalid = [name for name, ok in checks.items() if not ok]
    if invalid:
        raise _fail(roots, _("campos inválidos: {fields}").format(fields=", ".join(invalid)))
    assert isinstance(previous, dict)
    return State(
        status=data["status"],
        mode=data["mode"],
        components=list(data["components"]),
        previous=Previous(previous["color_scheme"], previous["desktop_theme"], previous["konsole_profile"]),
        files=dict(data["files"]),
        created_dirs=list(data["created_dirs"]),
        replaced=dict(data["replaced"]),
        backups=list(data["backups"]),
        layout=data.get("layout"),
        fonts=None if data.get("fonts") is None else dict(data["fonts"]),
        decoration=None if data.get("decoration") is None else dict(data["decoration"]),
        dolphin=None if data.get("dolphin") is None else dict(data["dolphin"]),
        style=None if data.get("style") is None else dict(data["style"]),
        vitral=None if data.get("vitral") is None else dict(data["vitral"]),
        wallpaper=None if data.get("wallpaper") is None else dict(data["wallpaper"]),
        cursors=None if data.get("cursors") is None else dict(data["cursors"]),
        splash=None if data.get("splash") is None else dict(data["splash"]),
        theme=data.get("theme"),
    )


def load_state(roots: Roots) -> State | None:
    path = roots.state / STATE_FILE
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise _fail(roots, str(exc)) from None
    return _parse(roots, data)


def save_state(roots: Roots, state: State) -> None:
    data = {"schema": SCHEMA, **asdict(state)}
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    atomic_write(roots.state / STATE_FILE, text.encode("utf-8"), mode=0o600)


def remove_state(roots: Roots) -> None:
    (roots.state / STATE_FILE).unlink(missing_ok=True)


@contextmanager
def locked(roots: Roots) -> Iterator[None]:
    """Impede duas operações do instalador ao mesmo tempo."""
    roots.state.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(roots.state / "lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise InstallError(_("outra operação do instalador está em andamento; nada foi alterado")) from None
        yield
    finally:
        os.close(fd)
