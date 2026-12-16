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
from matiz.i18n import N_, _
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
    # Textos marcados com N_ (title, summary e rótulos): traduzidos onde aparecem, com _().
    apply_label: str = N_("Aplicar")
    revert_label: str = N_("Desfazer")


ITEMS: tuple[Item, ...] = (
    Item(
        "theme",
        INSTALLER,
        N_("Tema"),
        N_(
            "Esquema de cores, tema do Plasma, perfil do Konsole, ícones, cursores, papel de parede, Kvantum, "
            "Vitral, tema global e fontes, na sua pasta pessoal; aplica cores, tema do Plasma e Konsole. "
            "Com outro tema instalado, troca de tema e reaplica o que estiver aplicado."
        ),
        ("install", "--theme", "{theme}", "--mode", "{mode}"),
        ("uninstall",),
        apply_label=N_("Instalar"),
        revert_label=N_("Desinstalar"),
    ),
    Item(
        "layout",
        INSTALLER,
        N_("Layout da área de trabalho"),
        N_("Barra superior, dock e widgets; os painéis atuais ficam num backup."),
        ("layout", "apply"),
        ("layout", "revert"),
    ),
    Item(
        "fonts",
        INSTALLER,
        N_("Fontes"),
        N_("Inter e JetBrains Mono em todos os aplicativos."),
        ("fonts", "apply"),
        ("fonts", "revert"),
    ),
    Item(
        "decoration",
        INSTALLER,
        N_("Decoração das janelas"),
        N_("Breeze com as cores e os botões do tema."),
        ("decoration", "apply"),
        ("decoration", "revert"),
    ),
    Item(
        "dolphin",
        INSTALLER,
        N_("Dolphin"),
        N_("Ajustes do tema no Dolphin."),
        ("dolphin", "apply"),
        ("dolphin", "revert"),
    ),
    Item(
        "style",
        INSTALLER,
        N_("Estilo dos aplicativos"),
        N_("Kvantum com o tema do modo e os ícones do tema."),
        ("style", "apply"),
        ("style", "revert"),
    ),
    Item(
        "vitral",
        INSTALLER,
        N_("Vitral"),
        N_("Vitral como gerenciador de arquivos padrão, com o Meta+E."),
        ("vitral", "apply"),
        ("vitral", "revert"),
    ),
    Item(
        "wallpaper",
        INSTALLER,
        N_("Papel de parede"),
        N_("Noite na serra em todas as áreas de trabalho e na tela de bloqueio."),
        ("wallpaper", "apply"),
        ("wallpaper", "revert"),
    ),
    Item(
        "cursors",
        INSTALLER,
        N_("Cursores"),
        N_("Os cursores do tema."),
        ("cursors", "apply"),
        ("cursors", "revert"),
    ),
    Item(
        "splash",
        INSTALLER,
        N_("Tela de abertura"),
        N_("Aparece depois do login, enquanto o Plasma carrega."),
        ("splash", "apply"),
        ("splash", "revert"),
    ),
    Item(
        "login-theme",
        SYSTEM,
        N_("Tela de login: tema"),
        N_("Copia o tema do SDDM e os cursores para o sistema e os escolhe; não troca o gerenciador de login."),
        ("install", "--theme", "{theme}", "--mode", "{mode}"),
        None,
        apply_label=N_("Instalar"),
    ),
    Item(
        "login-manager",
        SYSTEM,
        N_("Tela de login: usar o SDDM"),
        N_(
            "Troca o gerenciador de login pelo SDDM no próximo boot. "
            "Desfazer volta ao anterior e remove o tema do sistema."
        ),
        ("enable",),
        ("revert",),
        apply_label=N_("Usar o SDDM"),
        revert_label=N_("Voltar ao anterior"),
    ),
)
ITEMS_BY_KEY = {item.key: item for item in ITEMS}


@dataclass(frozen=True)
class Command:
    """Um comando de uma ação, antes de virar linha de comando."""

    tool: str
    args: tuple[str, ...]
    title: str  # já traduzido: vai para a janela de confirmação e para as mensagens

    @property
    def needs_password(self) -> bool:
        return self.tool == SYSTEM


def follows_installed_theme(item: Item) -> bool:
    """As partes da pasta pessoal que vêm do tema instalado: só valem quando ele é o editado."""
    return item.tool == INSTALLER and item.key != "theme"


def command_for(key: str, action: str, mode: str, theme: str) -> Command:
    item = ITEMS_BY_KEY.get(key)
    if item is None:
        raise ActionError(_("ação desconhecida: {key}").format(key=key))
    if mode not in MODES:
        raise ActionError(_("modo desconhecido: {mode}").format(mode=mode))
    if SLUG.fullmatch(theme) is None:
        raise ActionError(_("tema inválido: {theme!r}").format(theme=theme))
    if action == APPLY:
        args, label = item.apply, item.apply_label
    elif action == REVERT and item.revert is not None:
        args, label = item.revert, item.revert_label
    else:
        raise ActionError(_("{item}: a ação `{action}` não existe").format(item=_(item.title), action=action))
    values = {"{mode}": mode, "{theme}": theme}
    # "Instalar: Tema", "Desfazer: Fontes"...: a ação e a parte do tema.
    title = _("{action}: {item}").format(action=_(label), item=_(item.title))
    return Command(item.tool, tuple(values.get(a, a) for a in args), title)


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
        return (last[-1] if last else _("{action}: concluído.").format(action=command.title)), False
    if command.needs_password and not dry_run:
        if code == PKEXEC_DISMISSED:
            return _("A senha de administrador não foi confirmada. Nada foi alterado."), True
        if code == PKEXEC_FAILED:
            if text:
                message = _("O pkexec não conseguiu pedir a senha (há um agente de autenticação na sessão?): {detail}")
                return message.format(detail=text), True
            return _("O pkexec não conseguiu pedir a senha (há um agente de autenticação na sessão?)"), True
    return text or _("{action}: falhou (código {code}).").format(action=command.title, code=code), True


_UNEXPECTED = N_("{source}: resposta inesperada: {text}")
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
        raise ActionError(_(_UNEXPECTED).format(source="matiz-install status", text=text.strip()[:200]))
    return data


def parse_system_status(text: str) -> dict[str, Any]:
    data = _json(text, "matiz-system status")
    if not all(isinstance(data.get(key), bool) for key in ("theme", "cursors", "config", "overridden")) or not all(
        isinstance(data.get(key), (str, type(None))) for key in ("display_manager", "previous", "problem")
    ):
        raise ActionError(_(_UNEXPECTED).format(source="matiz-system status", text=text.strip()[:200]))
    return data


def _json(text: str, source: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        message = _("{source}: resposta que não é JSON ({error}): {text}")
        raise ActionError(message.format(source=source, error=exc, text=text.strip()[:200])) from exc
    if not isinstance(data, dict):
        raise ActionError(_(_UNEXPECTED).format(source=source, text=text.strip()[:200]))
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
        message = _("{program} não terminou em {seconds:.0f} s e foi encerrado")
        raise ActionError(message.format(program=Path(command[0]).name, seconds=timeout)) from exc
    except FileNotFoundError as exc:
        raise ActionError(_("{program} não encontrado").format(program=command[0])) from exc
    return done.returncode, done.stdout
