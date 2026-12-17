"""Ponte entre a interface QML e o catálogo, o tema e o sistema (ADR 0020)."""

from __future__ import annotations

import platform
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    Property,
    QFileSystemWatcher,
    QLibraryInfo,
    QObject,
    QProcess,
    QUrl,
    Signal,
    Slot,
    qVersion,
)

from matiz.i18n import _
from matiz_settings import apps, catalog
from matiz_settings.app import REPO_ROOT, data_dirs, read_metadata, read_theme

# Abre um módulo em Qt Widgets na janela do KDE.
KCMSHELL = "kcmshell6"


class SettingsBridge(QObject):
    themeChanged = Signal()
    message = Signal(str, bool)  # texto, é erro?
    # Outro `matiz-settings` pediu uma página ou um módulo (matiz_settings.launch): página, módulo, token.
    openRequested = Signal(str, str, str)

    def __init__(self, env: Mapping[str, str], theme_path: Path, theme: dict[str, Any], qt_platform: str) -> None:
        super().__init__()
        self._theme_path = theme_path
        self._theme = theme
        langs = catalog.languages(env)
        self._langs = langs
        self._data_dirs = data_dirs(env)
        self._apps: dict[str, apps.App] | None = None
        plugins = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))
        self._modules = catalog.read_modules([plugins], read_metadata, langs, qt_platform)
        self._sections = catalog.sections(self._modules, catalog.read_categories(catalog.CATEGORY_DIR, langs))
        # Trocar de modo (Glass/Solid) regrava o tema instalado: a janela acompanha.
        self._watcher = QFileSystemWatcher([str(theme_path)], self)
        self._watcher.fileChanged.connect(self._reload_theme)

    def _reload_theme(self, path: str) -> None:
        try:
            self._theme = read_theme(Path(path))
        except (OSError, ValueError) as exc:
            # Um arquivo pela metade (sendo regravado) fica com o tema anterior até a próxima mudança.
            self.message.emit(_("Tema do app não recarregado: {error}").format(error=exc), True)
        else:
            self.themeChanged.emit()
        if path not in self._watcher.files():
            self._watcher.addPath(path)

    @Property("QVariantMap", notify=themeChanged)
    def theme(self) -> dict[str, Any]:
        return self._theme

    @Property(list, constant=True)
    def sections(self) -> list[dict[str, object]]:
        return self._sections

    @Property("QVariantMap", constant=True)
    def about(self) -> dict[str, str]:
        return {"qt": qVersion(), "kernel": platform.release()}

    @Slot(str, result=list)
    def search(self, text: str) -> list[dict[str, object]]:
        return catalog.search(self._modules, text)

    @Slot(str, result="QVariantMap")
    def module(self, module_id: str) -> dict[str, object]:
        for module in self._modules:
            if module.id == module_id:
                return catalog.module_entry(module)
        return {}

    @Slot(str, result=bool)
    def openExternal(self, module_id: str) -> bool:
        """Abre um módulo em Qt Widgets na janela do KDE; False se o kcmshell6 não abriu."""
        started = QProcess.startDetached(KCMSHELL, [module_id])
        ok = bool(started[0] if isinstance(started, tuple) else started)
        if not ok:
            self.message.emit(
                _("Não foi possível abrir {module} ({program}).").format(module=module_id, program=KCMSHELL), True
            )
        return ok

    # --- Dock e papel de parede (etapa 3) ------------------------------------------------

    def _installed(self) -> dict[str, apps.App]:
        """Os apps do menu, lidos na primeira vez que a página Dock e widgets pede."""
        if self._apps is None:
            self._apps = {app.id: app for app in apps.installed_apps(self._data_dirs, self._langs)}
        return self._apps

    @Slot(result=list)
    def installedApps(self) -> list[dict[str, str]]:
        return [{"uri": app.uri, "name": app.name, "icon": app.icon} for app in self._installed().values()]

    @Slot(str, result=list)
    def describeApps(self, lines: str) -> list[dict[str, object]]:
        """Os atalhos do dock (o valor do token, um por linha) com nome e ícone."""
        uris = [line.strip() for line in lines.splitlines() if line.strip()]
        return apps.describe(uris, self._installed())

    @Slot(str, str, result=str)
    def themeWallpaper(self, theme: str, name: str) -> str:
        """URL da imagem do papel de parede do tema `theme` (pacote `name`); "" se não houver."""
        fallback = REPO_ROOT / "build" / theme / "glass" / "wallpapers"
        found = apps.theme_wallpaper(self._data_dirs, fallback, name)
        return QUrl.fromLocalFile(str(found)).toString() if found else ""
