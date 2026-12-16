"""Aplicar o tema pelo editor: o que cada ação roda, sem a interface (docs/editor.md).

O editor não reimplementa o instalador: chama `scripts/matiz-install` (pasta pessoal) e
`scripts/matiz-system` (tela de login, no sistema) com o build da edição salva. Cada ação passa
primeiro por `--dry-run`, cujo plano o usuário confirma; só então roda com `--yes`. O que precisa de
root roda pelo `pkexec`, que abre a janela de senha do Plasma e devolve 126 se ela for cancelada.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from matiz.errors import MatizError
from matiz.themes import SLUG

INSTALLER = "install"  # scripts/matiz-install: só a pasta pessoal
SYSTEM = "system"  # scripts/matiz-system: root, pelo pkexec
APPLY = "apply"
REVERT = "revert"
MODES = ("glass", "solid")
PKEXEC = "pkexec"
# pkexec: 126 = janela de senha cancelada ou sem permissão; 127 = falha ao autenticar (sem agente, por exemplo).
PKEXEC_DISMISSED = 126
PKEXEC_FAILED = 127
# Limite para os comandos da pasta pessoal. Os de root não têm limite: depois da senha o processo é do
# root, e o editor não poderia encerrá-lo; o matiz-system limita as próprias etapas (o greeter de teste).
TIMEOUT = 600.0
SDDM = "sddm.service"


class ActionError(MatizError):
    """Uma ação do editor não pôde rodar ou devolveu algo inesperado."""


@dataclass(frozen=True)
class Item:
    """Uma parte do tema que a página Aplicar mostra, com os comandos de aplicar e desfazer."""

    key: str
    tool: str
    title: str
    summary: str
    apply: tuple[str, ...]  # "{mode}" vira o modo escolhido; "{theme}", o tema editado
    revert: tuple[str, ...] | None
    apply_label: str = "Aplicar"
    revert_label: str = "Desfazer"


ITEMS: tuple[Item, ...] = (
    Item(
        "theme",
        INSTALLER,
        "Tema",
        "Esquema de cores, tema do Plasma, perfil do Konsole, ícones, cursores, papel de parede, Kvantum, "
        "Vitral, tema global e fontes, na sua pasta pessoal; aplica cores, tema do Plasma e Konsole. "
        "Com outro tema instalado, troca de tema e reaplica o que estiver aplicado.",
        ("install", "--theme", "{theme}", "--mode", "{mode}"),
        ("uninstall",),
        apply_label="Instalar",
        revert_label="Desinstalar",
    ),
    Item(
        "layout",
        INSTALLER,
        "Layout da área de trabalho",
        "Barra superior, dock e widgets; os painéis atuais ficam num backup.",
        ("layout", "apply"),
        ("layout", "revert"),
    ),
    Item(
        "fonts",
        INSTALLER,
        "Fontes",
        "Inter e JetBrains Mono em todos os aplicativos.",
        ("fonts", "apply"),
        ("fonts", "revert"),
    ),
    Item(
        "decoration",
        INSTALLER,
        "Decoração das janelas",
        "Breeze com as cores e os botões do tema.",
        ("decoration", "apply"),
        ("decoration", "revert"),
    ),
    Item("dolphin", INSTALLER, "Dolphin", "Ajustes do tema no Dolphin.", ("dolphin", "apply"), ("dolphin", "revert")),
    Item(
        "style",
        INSTALLER,
        "Estilo dos aplicativos",
        "Kvantum com o tema do modo e os ícones do tema.",
        ("style", "apply"),
        ("style", "revert"),
    ),
    Item(
        "vitral",
        INSTALLER,
        "Vitral",
        "Vitral como gerenciador de arquivos padrão, com o Meta+E.",
        ("vitral", "apply"),
        ("vitral", "revert"),
    ),
    Item(
        "wallpaper",
        INSTALLER,
        "Papel de parede",
        "Noite na serra em todas as áreas de trabalho e na tela de bloqueio.",
        ("wallpaper", "apply"),
        ("wallpaper", "revert"),
    ),
    Item("cursors", INSTALLER, "Cursores", "Os cursores do tema.", ("cursors", "apply"), ("cursors", "revert")),
    Item(
        "splash",
        INSTALLER,
        "Tela de abertura",
        "Aparece depois do login, enquanto o Plasma carrega.",
        ("splash", "apply"),
        ("splash", "revert"),
    ),
    Item(
        "login-theme",
        SYSTEM,
        "Tela de login: tema",
        "Copia o tema do SDDM e os cursores para o sistema e os escolhe; não troca o gerenciador de login.",
        ("install", "--theme", "{theme}", "--mode", "{mode}"),
        None,
        apply_label="Instalar",
    ),
    Item(
        "login-manager",
        SYSTEM,
        "Tela de login: usar o SDDM",
        "Troca o gerenciador de login pelo SDDM no próximo boot. "
        "Desfazer volta ao anterior e remove o tema do sistema.",
        ("enable",),
        ("revert",),
        apply_label="Usar o SDDM",
        revert_label="Voltar ao anterior",
    ),
)
ITEMS_BY_KEY = {item.key: item for item in ITEMS}


@dataclass(frozen=True)
class Command:
    """Um comando de uma ação, antes de virar linha de comando."""

    tool: str
    args: tuple[str, ...]
    title: str

    @property
    def needs_password(self) -> bool:
        return self.tool == SYSTEM


def follows_installed_theme(item: Item) -> bool:
    """As partes da pasta pessoal que vêm do tema instalado: só valem quando ele é o editado."""
    return item.tool == INSTALLER and item.key != "theme"


def command_for(key: str, action: str, mode: str, theme: str) -> Command:
    item = ITEMS_BY_KEY.get(key)
    if item is None:
        raise ActionError(f"ação desconhecida: {key}")
    if mode not in MODES:
        raise ActionError(f"modo desconhecido: {mode}")
    if SLUG.fullmatch(theme) is None:
        raise ActionError(f"tema inválido: {theme!r}")
    if action == APPLY:
        args, label = item.apply, item.apply_label
    elif action == REVERT and item.revert is not None:
        args, label = item.revert, item.revert_label
    else:
        raise ActionError(f"{item.title}: não há como {action}")
    values = {"{mode}": mode, "{theme}": theme}
    return Command(item.tool, tuple(values.get(a, a) for a in args), f"{label}: {item.title}")


def _script(repo_root: Path, tool: str) -> Path:
    return repo_root / "scripts" / ("matiz-install" if tool == INSTALLER else "matiz-system")


def argv(command: Command, repo_root: Path, build_dir: Path, *, dry_run: bool) -> list[str]:
    """A linha de comando: `--dry-run` para o plano, `--yes` (depois da confirmação na janela) para valer."""
    base = [str(_script(repo_root, command.tool)), "--build", str(build_dir), *command.args]
    if dry_run:
        return [*base, "--dry-run"]
    # O pkexec exige o caminho absoluto e limpa o ambiente; o matiz-system não depende dele.
    return [PKEXEC, *base, "--yes"] if command.needs_password else [*base, "--yes"]


def status_argv(tool: str, repo_root: Path, build_dir: Path) -> list[str]:
    return [str(_script(repo_root, tool)), "--build", str(build_dir), "status", "--json"]


def outcome(command: Command, code: int, output: str, *, dry_run: bool) -> tuple[str, bool]:
    """Mensagem para a interface e se é erro."""
    text = output.strip()
    if code == 0:
        if dry_run:
            return text, False
        last = [line for line in text.splitlines() if line.strip()]
        return (last[-1] if last else f"{command.title}: concluído."), False
    if command.needs_password and not dry_run:
        if code == PKEXEC_DISMISSED:
            return "A senha de administrador não foi confirmada. Nada foi alterado.", True
        if code == PKEXEC_FAILED:
            detail = f": {text}" if text else ""
            return f"O pkexec não conseguiu pedir a senha (há um agente de autenticação na sessão?){detail}", True
    return text or f"{command.title}: falhou (código {code}).", True


INSTALL_APPLIED = ("layout", "fonts", "wallpaper", "cursors", "decoration", "dolphin", "style", "vitral", "splash")


def parse_install_status(text: str) -> dict[str, Any]:
    data = _json(text, "matiz-install status")
    applied = data.get("applied")
    if (
        not isinstance(data.get("installed"), bool)
        or data.get("mode") not in (*MODES, None)
        or not isinstance(data.get("theme"), (str, type(None)))
        or not isinstance(applied, dict)
        or any(not isinstance(applied.get(key), bool) for key in INSTALL_APPLIED)
    ):
        raise ActionError(f"matiz-install status: resposta inesperada: {text.strip()[:200]}")
    return data


def parse_system_status(text: str) -> dict[str, Any]:
    data = _json(text, "matiz-system status")
    if not all(isinstance(data.get(key), bool) for key in ("theme", "cursors", "config", "overridden")) or not all(
        isinstance(data.get(key), (str, type(None))) for key in ("display_manager", "previous", "problem")
    ):
        raise ActionError(f"matiz-system status: resposta inesperada: {text.strip()[:200]}")
    return data


def _json(text: str, source: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ActionError(f"{source}: resposta que não é JSON ({exc}): {text.strip()[:200]}") from exc
    if not isinstance(data, dict):
        raise ActionError(f"{source}: resposta inesperada: {text.strip()[:200]}")
    return data


def applied(item: Item, install: dict[str, Any] | None, system: dict[str, Any] | None) -> bool | None:
    """Se a parte está aplicada; None quando o estado não pôde ser lido."""
    if item.tool == SYSTEM:
        if system is None:
            return None
        if item.key == "login-theme":
            return bool(system["theme"] and system["config"])
        return bool(system["display_manager"] == SDDM)
    if install is None:
        return None
    if item.key == "theme":
        return bool(install["installed"])
    return bool(install["applied"][item.key])


# (linha de comando, limite em segundos ou None) -> (código de saída, saída e erros juntos)
Runner = Callable[[Sequence[str], float | None], tuple[int, str]]


def run_process(command: Sequence[str], timeout: float | None) -> tuple[int, str]:
    """Roda sem terminal (as confirmações já foram feitas na janela) e junta saída e erros."""
    try:
        done = subprocess.run(
            list(command),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ActionError(f"{Path(command[0]).name} não terminou em {timeout:.0f} s e foi encerrado") from exc
    except FileNotFoundError as exc:
        raise ActionError(f"{command[0]} não encontrado") from exc
    return done.returncode, done.stdout
