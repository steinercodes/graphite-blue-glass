"""Aplicativo editor: `python -m gbg_editor` (ADR 0004, docs/editor.md)."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from gbg.errors import GbgError
from gbg_editor.session import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
QML_DIR = Path(__file__).resolve().parent / "qml"


def _user_dir(env: dict[str, str], variable: str, fallback: str) -> Path:
    home = Path(env.get("HOME") or Path.home())
    value = env.get(variable, "")
    # A especificação do XDG manda ignorar caminhos relativos.
    return Path(value) if value and Path(value).is_absolute() else home / fallback


def default_overrides(env: dict[str, str]) -> Path:
    """Onde ficam as personalizações (decisão de 2026-12-15, docs/editor.md)."""
    return _user_dir(env, "XDG_CONFIG_HOME", ".config") / "graphite-blue-glass" / "overrides.toml"


def default_build(env: dict[str, str]) -> Path:
    """O tema gerado com as personalizações: é dele que a página Aplicar instala."""
    return _user_dir(env, "XDG_CACHE_HOME", ".cache") / "graphite-blue-glass" / "build"


def _parser(env: dict[str, str]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gbg-editor", description="Editor do Graphite Blue Glass.")
    parser.add_argument(
        "--overrides",
        type=Path,
        default=default_overrides(env),
        help="arquivo de sobreposição a editar, criado ao salvar (padrão: %(default)s)",
    )
    parser.add_argument("--tokens", type=Path, default=REPO_ROOT / "palette" / "tokens.toml")
    parser.add_argument("--src", type=Path, default=REPO_ROOT / "src")
    parser.add_argument(
        "--build", type=Path, default=default_build(env), help="tema gerado e aplicado (padrão: %(default)s)"
    )
    parser.add_argument("--page", default="palette", help="página inicial (seção dos tokens, glass, contrast ou apply)")
    parser.add_argument("--screenshot", type=Path, help="salva uma captura da janela e sai (verificação)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser(dict(os.environ)).parse_args(argv)
    try:
        session = Session(args.tokens, args.overrides)
    except GbgError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    # Importados aqui: o resto do pacote (e a CLI) funciona sem PySide6.
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtWidgets import QApplication

    from gbg_editor.bridge import EditorBridge

    app = QApplication([sys.argv[0]])
    app.setApplicationName("gbg-editor")
    app.setApplicationDisplayName("Graphite Blue Glass")
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        QQuickStyle.setStyle("org.kde.desktop")
    bridge = EditorBridge(session, args.src, args.build, REPO_ROOT)
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"editor": bridge, "initialPage": args.page})
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        print("Erro: a interface QML não carregou (veja as mensagens acima).", file=sys.stderr)
        return 1
    if args.screenshot is not None:
        window = engine.rootObjects()[0]

        def capture() -> None:
            image = window.grabWindow()  # type: ignore[attr-defined]
            if not image.save(str(args.screenshot)):
                print(f"Erro: não foi possível salvar {args.screenshot}", file=sys.stderr)
                app.exit(1)
                return
            app.quit()

        QTimer.singleShot(1500, capture)
    return app.exec()
