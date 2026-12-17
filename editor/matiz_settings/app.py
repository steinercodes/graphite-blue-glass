"""Configurações do Matiz: `python -m matiz_settings` (ADR 0020, docs/settings.md)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Any

from matiz.errors import MatizError
from matiz.i18n import _
from matiz.themes import DEFAULT_THEME, available
from matiz_editor.app import default_build, default_overrides, installed_theme
from matiz_editor.session import Session
from matiz_settings import launch, quick

REPO_ROOT = Path(__file__).resolve().parents[2]
QML_DIR = Path(__file__).resolve().parent / "qml"
# O módulo QML em C++ (editor/settingshost/), compilado por `make settings`.
HOST_IMPORT_DIR = REPO_ROOT / "build-settings" / "qml"
THEME_FILE = "matiz-settings/theme.json"
# Versão do formato do tema do app (generator/matiz/apptheme.py).
THEME_FORMAT = 1
# Páginas do Matiz na lateral; as outras são as categorias dos módulos do KDE.
MATIZ_PAGES = (
    "appearance",
    "wallpaper",
    "dock",
    "shortcuts",
    "editor",
    "apply",
    "about",
    "sound",
    "network",
    "bluetooth",
    "display",
    "nightlight",
    "power",
    "notifications",
)


def read_metadata(path: Path) -> Mapping[str, Any] | None:
    """Metadados de um plugin do Qt, sem carregar a biblioteca."""
    from PySide6.QtCore import QPluginLoader

    data = QPluginLoader(str(path)).metaData()
    meta = data.get("MetaData") if data else None
    return dict(meta) if isinstance(meta, dict) else None


def data_dirs(env: Mapping[str, str]) -> list[Path]:
    """As pastas de dados do XDG, da do usuário às do sistema."""
    home = Path(env.get("HOME") or Path.home())
    data_home = env.get("XDG_DATA_HOME", "")
    dirs = [Path(data_home) if data_home and Path(data_home).is_absolute() else home / ".local/share"]
    dirs += [Path(d) for d in (env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]
    return dirs


def find_theme(env: Mapping[str, str], explicit: Path | None) -> Path | None:
    """O tema do app: o pedido, o instalado (o do modo ativo) ou o do build do repositório."""
    if explicit is not None:
        return explicit
    for directory in data_dirs(env):
        candidate = directory / THEME_FILE
        if candidate.is_file():
            return candidate
    theme = installed_theme(dict(env)) or DEFAULT_THEME
    built = REPO_ROOT / "build" / theme / "glass" / THEME_FILE
    return built if built.is_file() else None


def read_theme(path: Path) -> dict[str, Any]:
    """O JSON do tema do app; um formato de outra versão é recusado em vez de lido errado."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != THEME_FORMAT:
        raise ValueError(_("{path}: formato de tema desconhecido").format(path=path))
    return data


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="matiz-settings", description=_("Configurações do Matiz."))
    parser.add_argument("--theme-json", type=Path, help=_("tema do app (padrão: o instalado)"))
    parser.add_argument(
        "--page",
        default="",
        help=_("página inicial: {pages} ou uma categoria do KDE (padrão: Aparência; com o app aberto, a atual)").format(
            pages=", ".join(MATIZ_PAGES)
        ),
    )
    parser.add_argument("--module", default="", help=_("módulo do KDE a abrir (kcm_colors, por exemplo)"))
    parser.add_argument("--screenshot", type=Path, help=_("salva uma captura da janela e sai (verificação)"))
    return parser


def open_session(env: dict[str, str]) -> Session:
    """A edição do tema instalado (ou do padrão), com a sobreposição do usuário, como no editor."""
    themes_dir = REPO_ROOT / "themes"
    theme = installed_theme(env) or DEFAULT_THEME
    if theme not in available(themes_dir):
        theme = DEFAULT_THEME
    return Session(themes_dir, theme, default_overrides(env, theme))


def main(argv: Sequence[str] | None = None) -> int:
    env = dict(os.environ)
    args = _parser().parse_args(argv)
    request = launch.resolve(args.page, args.module, env.get("XDG_ACTIVATION_TOKEN", ""))
    # Uma janela só: com o app aberto, o pedido vai para ele. A captura de verificação sempre abre
    # a própria janela (e nunca entrega o pedido a um app aberto de verdade).
    sock = launch.socket_path(env) if args.screenshot is None else None
    if sock is not None:
        try:
            if launch.hand_off(sock, request):
                return 0
        except OSError as exc:
            print(_("Erro: as Configurações abertas não responderam ({error}).").format(error=exc), file=sys.stderr)
            return 1
    theme_path = find_theme(env, args.theme_json)
    if theme_path is None:
        print(
            _("Erro: tema do app não encontrado ({file}). Rode `make build` ou instale o tema.").format(
                file=THEME_FILE
            ),
            file=sys.stderr,
        )
        return 1
    try:
        theme = read_theme(theme_path)
    except (OSError, ValueError) as exc:
        print(_("Erro: {error}").format(error=exc), file=sys.stderr)
        return 1
    try:
        session = open_session(env)
    except MatizError as exc:
        print(_("Erro: {error}").format(error=exc), file=sys.stderr)
        return 1
    theme_build = REPO_ROOT / "build" / (installed_theme(env) or DEFAULT_THEME)
    quick_ui = quick.find_quick_ui([theme_build / "glass", theme_build / "solid"], data_dirs(env))
    if quick_ui is None:
        print(
            _("Erro: faltam os widgets do Matiz ({widget}). Rode `make build` ou instale o tema.").format(
                widget=quick.QUICK_WIDGET
            ),
            file=sys.stderr,
        )
        return 1
    if not (HOST_IMPORT_DIR / "org/graphiteblue/settings/qmldir").is_file():
        print(
            _("Erro: falta o módulo QML do app ({path}). Rode `make settings`.").format(path=HOST_IMPORT_DIR),
            file=sys.stderr,
        )
        return 1

    # Importados aqui: o catálogo e os testes funcionam sem PySide6.
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtQml import QQmlAbstractUrlInterceptor, QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtWidgets import QApplication

    from matiz_editor.bridge import EditorBridge, Translator
    from matiz_settings.bridge import SettingsBridge

    app = QApplication([sys.argv[0]])
    app.setApplicationName("matiz-settings")
    app.setApplicationDisplayName(_("Configurações"))
    app.setDesktopFileName("org.graphiteblue.settings")
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        # O estilo dos módulos do KDE, que seguem o Kvantum do tema.
        QQuickStyle.setStyle("org.kde.desktop")
    bridge = SettingsBridge(env, theme_path, theme, QGuiApplication.platformName())

    class QuickSettingsFolder(QQmlAbstractUrlInterceptor):
        """Troca a pasta `quicksettings` da QML do app pela do widget (matiz_settings.quick)."""

        def intercept(self, url: QUrl, kind: QQmlAbstractUrlInterceptor.DataType) -> QUrl:
            if url.isLocalFile():
                found = quick.redirect(Path(url.toLocalFile()), QML_DIR / quick.ALIAS, quick_ui)
                if found is not None:
                    return QUrl.fromLocalFile(str(found))
            return url

    engine = QQmlApplicationEngine()
    interceptor = QuickSettingsFolder()
    engine.addUrlInterceptor(interceptor)
    engine.addImportPath(str(HOST_IMPORT_DIR))
    engine.rootContext().setContextProperty("i18n", Translator(engine))
    # O editor de temas (ADR 0004) dentro das Configurações: as páginas Aparência, Editor e Aplicar.
    editor = EditorBridge(
        session, REPO_ROOT / "src", default_build(env), REPO_ROOT, overrides_for=partial(default_overrides, env)
    )
    # Filhos do motor: vivem até a QML ser destruída (variáveis locais sairiam antes, ao fechar, e as
    # ligações ainda avaliadas acusariam "null").
    bridge.setParent(engine)
    editor.setParent(engine)
    engine.setInitialProperties(
        {"settings": bridge, "editor": editor, "initialPage": request.page, "initialModule": request.module}
    )
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        print(_("Erro: a interface QML não carregou (veja as mensagens acima)."), file=sys.stderr)
        return 1
    server = None
    if sock is not None:
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        # Nenhuma janela respondeu: um soquete que esteja lá sobrou de um app que caiu.
        QLocalServer.removeServer(str(sock))
        if server.listen(str(sock)):
            server.newConnection.connect(partial(_accept, server, bridge))
        else:
            print(
                _("Aviso: sem janela única ({error}); cada chamada abre outra janela.").format(
                    error=server.errorString()
                ),
                file=sys.stderr,
            )
    if args.screenshot is not None:
        window = engine.rootObjects()[0]

        def capture() -> None:
            image = window.grabWindow()  # type: ignore[attr-defined]
            if not image.save(str(args.screenshot)):
                print(_("Erro: não foi possível salvar {path}").format(path=args.screenshot), file=sys.stderr)
                app.exit(1)
                return
            app.quit()

        QTimer.singleShot(2500, capture)
    code = app.exec()
    if server is not None:
        server.close()
    # O motor sai antes do interceptador: ao fechar, ele ainda resolve URLs da QML.
    del engine
    del interceptor
    return code


def _accept(server: Any, bridge: Any) -> None:
    """Lê os pedidos que chegam à janela aberta (uma linha de JSON cada) e os passa à QML."""
    while server.hasPendingConnections():
        connection = server.nextPendingConnection()
        received = bytearray()

        def read(connection: Any = connection, received: bytearray = received) -> None:
            received.extend(bytes(connection.readAll().data()))
            if len(received) > launch.MAX_REQUEST:
                connection.abort()
                return
            line, newline, _rest = bytes(received).partition(b"\n")
            if not newline:
                return
            connection.disconnectFromServer()
            request = launch.decode(line)
            if request is not None:
                bridge.openRequested.emit(request.page, request.module, request.token)

        connection.readyRead.connect(read)
        connection.disconnected.connect(connection.deleteLater)
