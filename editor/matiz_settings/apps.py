"""Apps instalados e os atalhos do dock (`layout.dock.apps`), sem a interface (ADR 0020).

O dock guarda URIs do Plasma: `applications:<id>.desktop` para um app e `preferred://filemanager`
ou `preferred://browser` para o padrão do sistema. Aqui elas ganham nome e ícone para a página
Dock e widgets, lidos dos arquivos .desktop como o menu do Plasma os lê.
"""

from __future__ import annotations

import configparser
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from matiz.i18n import N_, _
from matiz_settings.catalog import localized

APP_PREFIX = "applications:"
# Os apps padrão do sistema que o dock aceita, com o nome e o ícone mostrados.
PREFERRED = {
    "preferred://filemanager": (N_("Gerenciador de arquivos padrão"), "system-file-manager"),
    "preferred://browser": (N_("Navegador padrão"), "internet-web-browser"),
}


@dataclass(frozen=True)
class App:
    id: str
    name: str
    icon: str

    @property
    def uri(self) -> str:
        return APP_PREFIX + self.id


def parse_desktop(text: str, app_id: str, langs: Sequence[str]) -> App | None:
    """Um app do menu; None se o arquivo não é um app visível (NoDisplay, Hidden, outro tipo)."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        parser.read_string(text)
    except configparser.Error:
        # Um .desktop quebrado de outro pacote não derruba a lista; o menu do Plasma também o ignora.
        return None
    if not parser.has_section("Desktop Entry"):
        return None
    entry = parser["Desktop Entry"]
    if entry.get("Type") != "Application":
        return None
    if entry.get("NoDisplay", "").lower() == "true" or entry.get("Hidden", "").lower() == "true":
        return None
    return App(app_id, localized(entry, "Name", langs) or app_id, entry.get("Icon", ""))


def installed_apps(data_dirs: Iterable[Path], langs: Sequence[str]) -> list[App]:
    """Os apps do menu, pelo nome; num id repetido vale a primeira pasta (a do usuário antes da do sistema)."""
    found: dict[str, App | None] = {}
    for data in data_dirs:
        folder = data / "applications"
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.desktop")):
            app_id = path.relative_to(folder).as_posix().replace("/", "-")
            if app_id in found:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                found[app_id] = None
                continue
            found[app_id] = parse_desktop(text, app_id, langs)
    apps = [app for app in found.values() if app is not None]
    return sorted(apps, key=lambda app: app.name.casefold())


def describe(uris: Iterable[str], apps: Mapping[str, App]) -> list[dict[str, object]]:
    """Nome e ícone de cada atalho do dock; `missing` marca o app que não está instalado (o dock o pula)."""
    result: list[dict[str, object]] = []
    for uri in uris:
        if uri in PREFERRED:
            name, icon = PREFERRED[uri]
            result.append({"uri": uri, "name": _(name), "icon": icon, "missing": False})
            continue
        app = apps.get(uri.removeprefix(APP_PREFIX)) if uri.startswith(APP_PREFIX) else None
        result.append(
            {
                "uri": uri,
                "name": app.name if app else uri.removeprefix(APP_PREFIX).removesuffix(".desktop"),
                "icon": app.icon if app else "",
                "missing": app is None,
            }
        )
    return result


def theme_wallpaper(data_dirs: Iterable[Path], fallback: Path, name: str) -> Path | None:
    """A imagem do papel de parede do tema: o pacote instalado `wallpapers/<nome>` ou o do build.

    Entre as imagens do pacote, a mais larga (o Plasma escolhe pela tela; para a miniatura basta uma)."""
    for folder in [*(d / "wallpapers" / name for d in data_dirs), fallback / name]:
        images = folder / "contents" / "images"
        if images.is_dir():
            files = [p for p in images.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]
            if files:
                return max(files, key=lambda p: (_width(p.stem), p.name))
    return None


def _width(stem: str) -> int:
    head = stem.split("x", 1)[0]
    return int(head) if head.isdigit() else 0
