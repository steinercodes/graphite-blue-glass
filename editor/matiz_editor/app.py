"""Aplicativo editor: `python -m matiz_editor` (ADR 0004, docs/editor.md)."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from matiz.errors import MatizError
from matiz.i18n import _
from matiz.themes import DEFAULT_THEME, available
from matiz_editor.session import Session
from matiz_install.errors import InstallError
from matiz_install.paths import Roots
from matiz_install.state import load_state

REPO_ROOT = Path(__file__).resolve().parents[2]
QML_DIR = Path(__file__).resolve().parent / "qml"


def _user_dir(env: dict[str, str], variable: str, fallback: str) -> Path:
    home = Path(env.get("HOME") or Path.home())
    value = env.get(variable, "")
    # A especificação do XDG manda ignorar caminhos relativos.
    return Path(value) if value and Path(value).is_absolute() else home / fallback


def default_overrides(env: dict[str, str], theme: str) -> Path:
    """Onde ficam as personalizações de cada tema (decisão de 2026-12-15, docs/editor.md; ADR 0018)."""
    return _user_dir(env, "XDG_CONFIG_HOME", ".config") / "matiz" / "themes" / theme / "overrides.toml"


def installed_theme(env: dict[str, str]) -> str | None:
    """O tema instalado na pasta pessoal, para abrir o editor nele; só leitura."""
    try:
        state = load_state(Roots.from_env(env))
    except InstallError:
        # Registro ilegível: o editor abre o tema padrão; `matiz-install status` mostra o problema.
        return None
    return state.theme if state is not None else None


def default_build(env: dict[str, str]) -> Path:
    """O tema gerado com as personalizações: é dele que a página Aplicar instala."""
    return _user_dir(env, "XDG_CACHE_HOME", ".cache") / "matiz" / "build"


def _parser(env: dict[str, str]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="matiz-editor", description=_("Editor de temas do Matiz."))
    parser.add_argument(
        "--theme",
        help=_("tema a editar, de themes/ (padrão: o instalado; sem ele, {theme})").format(theme=DEFAULT_THEME),
    )
    parser.add_argument(
        "--overrides",
        type=Path,
        help=_("arquivo de sobreposição a editar, criado ao salvar, só deste tema (padrão: {path})").format(
            path="~/.config/matiz/themes/<tema>/overrides.toml"
        ),
    )
    parser.add_argument("--themes-dir", type=Path, default=REPO_ROOT / "themes")
    parser.add_argument("--src", type=Path, default=REPO_ROOT / "src")
    parser.add_argument(
        "--build", type=Path, default=default_build(env), help=_("tema gerado e aplicado (padrão: %(default)s)")
    )
    parser.add_argument(
        "--page", default="palette", help=_("página inicial (seção dos tokens, glass, contrast ou apply)")
    )
    parser.add_argument("--screenshot", type=Path, help=_("salva uma captura da janela e sai (verificação)"))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    env = dict(os.environ)
    args = _parser(env).parse_args(argv)
    theme = args.theme or installed_theme(env) or DEFAULT_THEME
    if theme not in available(args.themes_dir):
        # O tema instalado pode ter saído do repositório; o padrão sempre existe.
        theme = args.theme or DEFAULT_THEME
    overrides_for = None if args.overrides else partial(default_overrides, env)
    try:
        session = Session(args.themes_dir, theme, args.overrides or default_overrides(env, theme))
    except MatizError as exc:
        print(_("Erro: {error}").format(error=exc), file=sys.stderr)
        return 1

    # Importados aqui: o resto do pacote (e a CLI) funciona sem PySide6.
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtWidgets import QApplication

    from matiz_editor.bridge import EditorBridge, Translator

    app = QApplication([sys.argv[0]])
    app.setApplicationName("matiz-editor")
    app.setApplicationDisplayName("Matiz")
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        QQuickStyle.setStyle("org.kde.desktop")
    bridge = EditorBridge(session, args.src, args.build, REPO_ROOT, overrides_for=overrides_for)
    engine = QQmlApplicationEngine()
    # Filho do motor: vive até a QML ser destruída (uma variável local sai antes, ao fechar, e as
    # ligações que ainda chamam i18n.t acusariam "null").
    engine.rootContext().setContextProperty("i18n", Translator(engine))
    engine.setInitialProperties({"editor": bridge, "initialPage": args.page})
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        print(_("Erro: a interface QML não carregou (veja as mensagens acima)."), file=sys.stderr)
        return 1
    if args.screenshot is not None:
        window = engine.rootObjects()[0]

        def capture() -> None:
            image = window.grabWindow()  # type: ignore[attr-defined]
            if not image.save(str(args.screenshot)):
                print(_("Erro: não foi possível salvar {path}").format(path=args.screenshot), file=sys.stderr)
                app.exit(1)
                return
            app.quit()

        QTimer.singleShot(1500, capture)
    return app.exec()
