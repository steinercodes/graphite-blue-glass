"""Linha de comando: `python -m matiz_install <operação>` (ou `scripts/matiz-install`).

Códigos de saída: 0 sucesso ou simulação; 1 recusado, cancelado ou falhou;
2 uso incorreto (argparse).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TextIO

from matiz.errors import MatizError
from matiz.i18n import _
from matiz.themes import DEFAULT_THEME, SLUG
from matiz_install import YES_ANSWERS
from matiz_install.artifacts import COMPONENT_IDS
from matiz_install.errors import InstallError
from matiz_install.installer import DOCK_POSITIONS, Installer
from matiz_install.kde import Kde, Runner, SystemRunner
from matiz_install.paths import Roots
from matiz_install.state import MODES

REPO_ROOT = Path(__file__).resolve().parents[2]


def _theme(value: str) -> str:
    if SLUG.fullmatch(value) is None:
        raise argparse.ArgumentTypeError(_("nome de tema inválido: {name!r}").format(name=value))
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="matiz-install",
        description=_("Instalador do Matiz. Mostra o plano e pede confirmação antes de alterar algo."),
    )
    parser.add_argument("--build", type=Path, default=REPO_ROOT / "build", help=_("artefatos gerados (padrão: build/)"))
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("doctor", help=_("diagnóstico somente leitura"))
    status = commands.add_parser("status", help=_("o que está instalado e aplicado"))
    status.add_argument("--json", action="store_true", help=_("em JSON, para programas (o editor)"))

    backup = commands.add_parser("backup", help=_("backup das configurações de aparência e layout"))
    backup.add_argument("--list", action="store_true", help=_("só lista os backups existentes"))

    install = commands.add_parser("install", help=_("instala, atualiza ou troca o tema e o aplica na sessão"))
    install.add_argument(
        "--theme",
        type=_theme,
        help=_("tema do build (padrão: o instalado; na primeira vez, {theme}); outro troca de tema").format(
            theme=DEFAULT_THEME
        ),
    )
    install.add_argument("--mode", choices=MODES, default="glass", help=_("modo aplicado (padrão: glass)"))
    install.add_argument(
        "--component",
        action="append",
        choices=COMPONENT_IDS,
        dest="components",
        help=_("instala só este componente (repetível; padrão: todos)"),
    )
    install.add_argument(
        "--replace-existing", action="store_true", help=_("substitui arquivos preexistentes (com backup)")
    )
    install.add_argument("--force", action="store_true", help=_("sobrescreve arquivos instalados que foram editados"))
    install.add_argument("--no-apply", dest="apply", action="store_false", help=_("só copia os arquivos"))

    mode = commands.add_parser("mode", help=_("alterna entre Glass e Solid"))
    mode.add_argument("mode", choices=MODES)

    layout = commands.add_parser("layout", help=_("barra superior, dock e widgets da área de trabalho"))
    layout_commands = layout.add_subparsers(dest="layout_command", required=True)
    layout_apply = layout_commands.add_parser("apply", help=_("troca os painéis pelo layout (com backup)"))
    layout_dock = layout_commands.add_parser("dock", help=_("muda o dock de borda"))
    layout_dock.add_argument("position", choices=tuple(DOCK_POSITIONS))
    layout_launcher = layout_commands.add_parser(
        "launcher", help=_("troca o menu de aplicativos da barra pelo lançador do Matiz (com backup)")
    )
    layout_tray = layout_commands.add_parser(
        "tray", help=_("arruma a barra com a bandeja, o relógio, o sino e a engrenagem da sessão do Matiz (com backup)")
    )
    layout_revert = layout_commands.add_parser("revert", help=_("volta aos painéis de antes do layout"))

    fonts = commands.add_parser("fonts", help=_("fontes do tema em todos os aplicativos"))
    font_commands = fonts.add_subparsers(dest="fonts_command", required=True)
    fonts_apply = font_commands.add_parser("apply", help=_("usa Inter e JetBrains Mono no KDE (registra as atuais)"))
    fonts_revert = font_commands.add_parser("revert", help=_("volta às fontes de antes do `fonts apply`"))

    decoration = commands.add_parser("decoration", help=_("decoração Breeze do tema nas janelas"))
    decoration_commands = decoration.add_subparsers(dest="decoration_command", required=True)
    decoration_apply = decoration_commands.add_parser(
        "apply", help=_("título à esquerda, botões e contorno do tema (registra os atuais)")
    )
    decoration_revert = decoration_commands.add_parser(
        "revert", help=_("volta à decoração de antes do `decoration apply`")
    )

    dolphin = commands.add_parser("dolphin", help=_("ajustes do tema no Dolphin"))
    dolphin_commands = dolphin.add_subparsers(dest="dolphin_command", required=True)
    dolphin_apply = dolphin_commands.add_parser(
        "apply", help=_("barra de ferramentas só com ícones e demais ajustes (registra os atuais)")
    )
    dolphin_revert = dolphin_commands.add_parser("revert", help=_("volta aos ajustes de antes do `dolphin apply`"))

    style = commands.add_parser("style", help=_("estilo Kvantum dos aplicativos Qt e ícones do tema"))
    style_commands = style.add_subparsers(dest="style_command", required=True)
    style_apply = style_commands.add_parser(
        "apply", help=_("usa o Kvantum com o tema do modo e os ícones de pastas (registra os atuais)")
    )
    style_revert = style_commands.add_parser("revert", help=_("volta ao estilo e aos ícones de antes do `style apply`"))

    vitral = commands.add_parser("vitral", help=_("Vitral como gerenciador de arquivos padrão"))
    vitral_commands = vitral.add_subparsers(dest="vitral_command", required=True)
    vitral_apply = vitral_commands.add_parser(
        "apply", help=_('abre pastas e "mostrar na pasta" no Vitral (registra o gerenciador atual)')
    )
    vitral_revert = vitral_commands.add_parser(
        "revert", help=_("volta ao gerenciador de arquivos de antes do `vitral apply`")
    )

    wallpaper = commands.add_parser("wallpaper", help=_("papel de parede do tema"))
    wallpaper_commands = wallpaper.add_subparsers(dest="wallpaper_command", required=True)
    wallpaper_apply = wallpaper_commands.add_parser(
        "apply", help=_("nas áreas de trabalho e na tela de bloqueio (registra o atual)")
    )
    wallpaper_revert = wallpaper_commands.add_parser(
        "revert", help=_("volta ao papel de parede de antes do `wallpaper apply`")
    )

    cursors = commands.add_parser("cursors", help=_("cursores do tema"))
    cursor_commands = cursors.add_subparsers(dest="cursors_command", required=True)
    cursors_apply = cursor_commands.add_parser("apply", help=_("usa os cursores do tema (registra os atuais)"))
    cursors_revert = cursor_commands.add_parser("revert", help=_("volta aos cursores de antes do `cursors apply`"))

    splash = commands.add_parser("splash", help=_("tela de abertura do tema (no login)"))
    splash_commands = splash.add_subparsers(dest="splash_command", required=True)
    splash_apply = splash_commands.add_parser("apply", help=_("usa a tela de abertura do tema (registra a atual)"))
    splash_revert = splash_commands.add_parser("revert", help=_("volta à tela de abertura de antes do `splash apply`"))

    restore = commands.add_parser("restore", help=_("restaura um backup (padrão: o mais recente)"))
    restore.add_argument("backup_id", nargs="?", metavar="ID")

    uninstall = commands.add_parser("uninstall", help=_("volta ao tema anterior e remove os arquivos instalados"))
    uninstall.add_argument("--force", action="store_true", help=_("remove mesmo sem esquema de cores anterior"))

    for sub in (
        install,
        mode,
        layout_apply,
        layout_dock,
        layout_launcher,
        layout_tray,
        layout_revert,
        fonts_apply,
        fonts_revert,
        decoration_apply,
        decoration_revert,
        dolphin_apply,
        dolphin_revert,
        style_apply,
        style_revert,
        vitral_apply,
        vitral_revert,
        wallpaper_apply,
        wallpaper_revert,
        cursors_apply,
        cursors_revert,
        splash_apply,
        splash_revert,
        restore,
        uninstall,
    ):
        sub.add_argument("--dry-run", action="store_true", help=_("mostra o plano e não altera nada"))
        sub.add_argument("--yes", "-y", action="store_true", help=_("não pede confirmação"))
    return parser


def _confirmer(assume_yes: bool, stdin: TextIO, out: TextIO) -> Callable[[str], bool]:
    def confirm(question: str) -> bool:
        if assume_yes:
            return True
        if not stdin.isatty():
            raise InstallError(
                _("é preciso confirmar, mas a entrada não é um terminal: revise com --dry-run e use --yes")
            )
        out.write(f"{question} {_('[s/N]')} ")
        out.flush()
        return stdin.readline().strip().lower() in YES_ANSWERS

    return confirm


def main(
    argv: Sequence[str] | None = None,
    out: TextIO = sys.stdout,
    err: TextIO = sys.stderr,
    stdin: TextIO = sys.stdin,
    env: Mapping[str, str] | None = None,
    runner: Runner | None = None,
) -> int:
    args = _parser().parse_args(argv)
    env = os.environ if env is None else env
    try:
        installer = Installer(
            roots=Roots.from_env(env),
            kde=Kde(runner or SystemRunner()),
            build_dir=args.build.expanduser().resolve(),
            out=out,
            confirm=_confirmer(getattr(args, "yes", False), stdin, out),
            env=env,
            theme=getattr(args, "theme", None),
        )
        command = args.command
        if command == "doctor":
            return installer.doctor()
        if command == "status":
            if args.json:
                out.write(json.dumps(installer.status_data(), ensure_ascii=False, sort_keys=True) + "\n")
                return 0
            return installer.status()
        if command == "backup":
            return installer.show_backups() if args.list else installer.backup()
        if command == "install":
            return installer.install(
                args.mode,
                args.components,
                replace_existing=args.replace_existing,
                force=args.force,
                apply=args.apply,
                dry_run=args.dry_run,
            )
        if command == "mode":
            return installer.set_mode(args.mode, dry_run=args.dry_run)
        if command == "layout":
            if args.layout_command == "apply":
                return installer.layout_apply(dry_run=args.dry_run)
            if args.layout_command == "dock":
                return installer.layout_dock(args.position, dry_run=args.dry_run)
            if args.layout_command == "launcher":
                return installer.layout_launcher(dry_run=args.dry_run)
            if args.layout_command == "tray":
                return installer.layout_tray(dry_run=args.dry_run)
            return installer.layout_revert(dry_run=args.dry_run)
        if command == "fonts":
            if args.fonts_command == "apply":
                return installer.fonts_apply(dry_run=args.dry_run)
            return installer.fonts_revert(dry_run=args.dry_run)
        if command in {"decoration", "dolphin", "style", "vitral", "splash"}:
            if getattr(args, f"{command}_command") == "apply":
                return installer.settings_apply(command, dry_run=args.dry_run)
            return installer.settings_revert(command, dry_run=args.dry_run)
        if command == "wallpaper":
            if args.wallpaper_command == "apply":
                return installer.wallpaper_apply(dry_run=args.dry_run)
            return installer.wallpaper_revert(dry_run=args.dry_run)
        if command == "cursors":
            if args.cursors_command == "apply":
                return installer.cursors_apply(dry_run=args.dry_run)
            return installer.cursors_revert(dry_run=args.dry_run)
        if command == "restore":
            return installer.restore(args.backup_id, dry_run=args.dry_run)
        return installer.uninstall(force=args.force, dry_run=args.dry_run)
    except MatizError as exc:
        print(_("Erro: {error}").format(error=exc), file=err)
        return 1
    except OSError as exc:
        print(
            _(
                "Erro de sistema: {error}\nO que já foi feito está registrado; rode `status` e repita a operação."
            ).format(error=exc),
            file=err,
        )
        return 1
