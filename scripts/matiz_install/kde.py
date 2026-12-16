"""Ferramentas oficiais do KDE. Toda chamada externa passa por um `Runner` injetável."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from matiz.i18n import _
from matiz_install.errors import InstallError

REQUIRED_TOOLS = ("kreadconfig6", "kwriteconfig6", "plasma-apply-colorscheme", "plasma-apply-desktoptheme")
# Layout: scripts no plasmashell por D-Bus; para restaurar painéis, o shell precisa estar parado.
LAYOUT_TOOLS = ("qdbus6", "systemctl")
SHELL_SERVICE = "plasma-plasmashell.service"
DEFAULT_DESKTOP_THEME = "default"
# Atalhos globais (kglobalacceld, dentro do KWin no Plasma 6): a mesma interface D-Bus das
# Configurações do Sistema. O serviço guarda os atalhos em memória; editar o
# kglobalshortcutsrc com ele rodando não teria efeito.
GLOBAL_ACCEL = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel")
LAUNCH_ACTION = "_launch"  # ação de iniciar de um aplicativo (componente = nome do .desktop)
# Um QKeySequence no D-Bus: quatro inteiros (teclas + modificadores), zero nos não usados.
KeySequence = tuple[int, int, int, int]
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ +-]*")


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class Runner(Protocol):
    def run(self, args: Sequence[str]) -> CommandResult: ...

    def which(self, name: str) -> str | None: ...


class SystemRunner:
    """Executa comandos sem shell, com tempo-limite."""

    def __init__(self, timeout: float = 60) -> None:
        self.timeout = timeout

    def run(self, args: Sequence[str]) -> CommandResult:
        try:
            done = subprocess.run(list(args), capture_output=True, text=True, timeout=self.timeout, check=False)
        except FileNotFoundError:
            raise InstallError(_("{command}: comando não encontrado").format(command=args[0])) from None
        except subprocess.TimeoutExpired:
            raise InstallError(
                _("{command}: sem resposta em {seconds} s").format(command=args[0], seconds=f"{self.timeout:g}")
            ) from None
        return CommandResult(done.returncode, done.stdout, done.stderr)

    def which(self, name: str) -> str | None:
        return shutil.which(name)


@dataclass(frozen=True)
class ActiveNames:
    """O que está aplicado: esquema de cores, tema do Plasma e perfil padrão do Konsole."""

    color_scheme: str | None
    desktop_theme: str
    konsole_profile: str | None


def check_name(name: str) -> str:
    """Recusa nomes que uma ferramenta poderia ler como opção ou caminho."""
    if not _NAME.fullmatch(name):
        raise InstallError(_("nome de tema inválido: {name!r}").format(name=name))
    return name


def _groups(group: str) -> list[str]:
    """Grupos aninhados vêm como no arquivo, "A][B"; cada nível vira um `--group`."""
    args: list[str] = []
    for name in group.split("]["):
        args += ["--group", name]
    return args


class Kde:
    def __init__(self, runner: Runner) -> None:
        self.runner = runner

    def _run(self, args: list[str]) -> str:
        result = self.runner.run(args)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip() or _("sem mensagem")
            raise InstallError(
                _("{command} falhou (código {code}): {detail}").format(
                    command=f"`{' '.join(args)}`", code=result.returncode, detail=detail
                )
            )
        return result.stdout

    def missing_tools(self, names: Sequence[str] = REQUIRED_TOOLS) -> list[str]:
        return [name for name in names if self.runner.which(name) is None]

    def read(self, file: str, group: str, key: str, default: str = "") -> str:
        """Lê uma chave com o kreadconfig6. `file` é um nome em $XDG_CONFIG_HOME ou um caminho absoluto."""
        args = ["kreadconfig6", "--file", file, *_groups(group), "--key", key]
        if default:
            args += ["--default", default]
        return self._run(args).rstrip("\n")

    def write(self, file: str, group: str, key: str, value: str) -> None:
        self._run(["kwriteconfig6", "--file", file, *_groups(group), "--key", key, "--notify", "--", value])

    def delete(self, file: str, group: str, key: str) -> None:
        self._run(["kwriteconfig6", "--file", file, *_groups(group), "--key", key, "--notify", "--delete", "--", ""])

    def apply_color_scheme(self, name: str) -> None:
        self._run(["plasma-apply-colorscheme", check_name(name)])

    def apply_desktop_theme(self, name: str) -> None:
        self._run(["plasma-apply-desktoptheme", check_name(name)])

    def apply_cursor_theme(self, name: str) -> None:
        """Grava o tema de cursores e avisa a sessão: o KWin troca o cursor e os aplicativos
        iniciados depois recebem o tema no ambiente (XCURSOR_THEME)."""
        self._run(["plasma-apply-cursortheme", check_name(name)])

    def evaluate_script(self, script: str) -> str:
        """Roda um script da API de scripts do Plasma no plasmashell e devolve o que ele imprimiu."""
        return self._run(
            ["qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", script]
        )

    def shell_running(self) -> bool:
        """O plasmashell roda como serviço do systemd do usuário (padrão do Plasma 6)?"""
        return self.runner.run(["systemctl", "--user", "is-active", "--quiet", SHELL_SERVICE]).returncode == 0

    def stop_shell(self) -> None:
        """Para o plasmashell e espera: ao sair ele grava a configuração dos painéis."""
        self._run(["systemctl", "--user", "stop", SHELL_SERVICE])

    def start_shell(self) -> None:
        self._run(["systemctl", "--user", "start", SHELL_SERVICE])

    def notify_font_change(self) -> None:
        """Os sinais do módulo de fontes das Configurações do Sistema.

        A integração do Plasma (KDEPlasmaPlatformTheme6) relê as fontes em
        `org.kde.KDEPlatformTheme.refreshFonts`; `KGlobalSettings.notifyChange`
        (FontChanged = 1) atende os demais ouvintes.
        """
        self._run(
            ["dbus-send", "--session", "--type=signal", "/KDEPlatformTheme", "org.kde.KDEPlatformTheme.refreshFonts"]
        )
        self._run(
            [
                "dbus-send",
                "--session",
                "--type=signal",
                "/KGlobalSettings",
                "org.kde.KGlobalSettings.notifyChange",
                "int32:1",
                "int32:0",
            ]
        )

    def reload_dbus(self) -> None:
        """Faz o barramento da sessão reler os arquivos de serviço.

        O dbus-broker 37 relê sozinho as pastas que já existiam, mas não uma pasta de
        serviços criada depois do início da sessão (verificado no Plasma 6.8.4).
        """
        self._run(
            [
                "dbus-send",
                "--session",
                "--print-reply",
                "--dest=org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus.ReloadConfig",
            ]
        )

    def launch_shortcut(self, desktop: str) -> list[KeySequence]:
        """Atalhos globais que iniciam o aplicativo `desktop` (por exemplo org.kde.dolphin.desktop)."""
        out = self._run(
            [
                "busctl",
                "--user",
                "--json=short",
                "call",
                *GLOBAL_ACCEL,
                "shortcutKeys",
                "as",
                "4",
                desktop,
                LAUNCH_ACTION,
                "",
                "",
            ]
        )
        unexpected = InstallError(
            _("atalhos de {app}: resposta inesperada do kglobalaccel: {output!r}").format(
                app=desktop, output=out.strip()
            )
        )
        try:
            structs = json.loads(out)["data"][0]
            sequences = [[int(k) for k in struct[0]] for struct in structs]
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise unexpected from error
        keys: list[KeySequence] = []
        for seq in sequences:
            if len(seq) != 4:
                raise unexpected
            keys.append((seq[0], seq[1], seq[2], seq[3]))
        return keys

    def set_launch_shortcut(self, desktop: str, name: str, keys: Sequence[KeySequence]) -> None:
        """Troca os atalhos que iniciam `desktop`, como a página de atalhos das Configurações do Sistema.

        `doRegister` cria a ação de um aplicativo que ainda não tem atalho; `name` é o nome
        mostrado nas Configurações (vazio mantém o atual).
        """
        # O busctl recebe a assinatura do método inteira num só argumento, seguida dos valores.
        action = ["4", desktop, LAUNCH_ACTION, name, name]
        self._run(["busctl", "--user", "call", *GLOBAL_ACCEL, "doRegister", "as", *action])
        values = [str(len(keys))]
        for seq in keys:
            values += ["4", *(str(k) for k in seq)]
        self._run(["busctl", "--user", "call", *GLOBAL_ACCEL, "setForeignShortcutKeys", "asa(ai)", *action, *values])

    def reconfigure_kwin(self) -> None:
        """Faz o KWin reler a configuração (fonte da barra de título)."""
        self._run(["qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"])

    def refresh_fonts(self, directory: str) -> None:
        """Atualiza o cache do fontconfig da pasta de fontes do tema (o fontconfig também detecta sozinho)."""
        self._run(["fc-cache", "-f", directory])

    def active(
        self, kdeglobals: str = "kdeglobals", plasmarc: str = "plasmarc", konsolerc: str = "konsolerc"
    ) -> ActiveNames:
        """Nomes aplicados na sessão ou, com caminhos absolutos, os gravados em arquivos de backup."""
        return ActiveNames(
            color_scheme=self.read(kdeglobals, "General", "ColorScheme") or None,
            desktop_theme=self.read(plasmarc, "Theme", "name", default=DEFAULT_DESKTOP_THEME),
            konsole_profile=self.read(konsolerc, "Desktop Entry", "DefaultProfile") or None,
        )
