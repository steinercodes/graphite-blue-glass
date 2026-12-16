"""Artefatos validados de `build/` e os componentes instaláveis.

O layout de `build/<modo>/` espelha $XDG_DATA_HOME: `color-schemes/`, `konsole/`,
`plasma/desktoptheme/`, `plasma/look-and-feel/`, `plasma/plasmoids/`, `icons/`,
`themes/` (Kvantum), `vitral/`, `wallpapers/` e `fonts/`. A exceção é `home/`, relativo ao
$HOME: o tema de cursores vai para `~/.icons/`, o único lugar de usuário em que o
`plasma-apply-cursortheme` e as Configurações procuram cursores (ADR 0015). Os dois modos são instalados
juntos, para que trocar de modo seja só reaplicar nomes; quando um caminho existe nos dois
modos (o perfil do Konsole e os widgets), vale o do modo ativo.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from matiz.build import read_manifest
from matiz_install.backup import sha256
from matiz_install.errors import InstallError
from matiz_install.kde import check_name
from matiz_install.paths import Location
from matiz_install.state import MODES


@dataclass(frozen=True)
class Component:
    id: str
    title: str
    prefixes: tuple[str, ...]


COMPONENTS = (
    Component("color-scheme", "Esquema de cores", ("color-schemes/",)),
    Component("plasma-theme", "Tema do Plasma", ("plasma/desktoptheme/",)),
    Component("konsole", "Konsole (esquema e perfil)", ("konsole/",)),
    # Antes do global-theme, que leva o resto de `icons/` (o ícone do lançador).
    Component("icons", "Ícones de pastas e lixeira", ("icons/GraphiteBlue/",)),
    Component("cursors", "Cursores", ("home/.icons/",)),
    Component("wallpaper", "Papel de parede Noite na serra", ("wallpapers/",)),
    Component("kvantum", "Estilo Kvantum dos aplicativos Qt", ("themes/",)),
    # O tema do Vitral (ADR 0014): só o do modo ativo; trocar de modo o regrava, e o Vitral
    # aberto recarrega sozinho.
    Component("vitral", "Tema do gerenciador de arquivos Vitral", ("vitral/",)),
    Component(
        "global-theme",
        "Tema global (layout, widgets e ícone do lançador)",
        ("plasma/look-and-feel/", "plasma/plasmoids/", "icons/"),
    ),
    Component("fonts", "Fontes Inter e JetBrains Mono", ("fonts/",)),
)
COMPONENT_IDS = tuple(component.id for component in COMPONENTS)
# Gerados, mas não instalados. `installer/` traz dados que o próprio instalador lê;
# `sddm/` é do sistema (/usr/share/sddm/themes), instalado pelo script de sistema (ADR 0016).
INSTALLER_DATA = "installer/"
NOT_INSTALLED = ("preview/", "sddm/", INSTALLER_DATA)


@dataclass(frozen=True)
class Names:
    color_scheme: str
    desktop_theme: str
    konsole_profile: str
    global_theme: str

    @property
    def layout_script(self) -> str:
        """Script de layout do tema global, relativo a $XDG_DATA_HOME."""
        return f"plasma/look-and-feel/{self.global_theme}/contents/layouts/org.kde.plasma.desktop-layout.js"


def component_of(path: str) -> Component | None:
    for component in COMPONENTS:
        if path.startswith(component.prefixes):
            return component
    if path.startswith(NOT_INSTALLED):
        return None
    raise InstallError(f"build: {path} não pertence a nenhum componente instalável; atualize o instalador")


HOME_PREFIX = "home/"


def location_of(path: str) -> Location:
    """Onde um caminho do build (arquivo ou pasta) fica no sistema: `home/…` em $HOME, o resto em $XDG_DATA_HOME."""
    if path == HOME_PREFIX.rstrip("/"):
        return Location("home", ".")
    if path.startswith(HOME_PREFIX):
        return Location("home", path.removeprefix(HOME_PREFIX))
    return Location("data", path)


def package_of(path: str, component: Component) -> str:
    """Primeira pasta depois do prefixo do componente: o pacote ou o tema."""
    prefix = next(p for p in component.prefixes if path.startswith(p))
    return PurePosixPath(path.removeprefix(prefix)).parts[0]


def other_mode(mode: str) -> str:
    return "solid" if mode == "glass" else "glass"


@dataclass(frozen=True)
class Artifacts:
    files: dict[str, dict[str, bytes]]
    names: dict[str, Names]

    def desired(self, mode: str, components: Iterable[str]) -> dict[str, bytes]:
        """Arquivos a instalar, relativos a $XDG_DATA_HOME. O modo ativo vence nos caminhos comuns."""
        selected = set(components)
        result: dict[str, bytes] = {}
        for current in (other_mode(mode), mode):
            for path, data in self.files[current].items():
                component = component_of(path)
                if component is not None and component.id in selected:
                    result[path] = data
        return result


@dataclass(frozen=True)
class NameSets:
    color_schemes: frozenset[str]
    desktop_themes: frozenset[str]
    konsole_profiles: frozenset[str]
    global_themes: frozenset[str] = frozenset()


def names_in(paths: Iterable[str]) -> NameSets:
    """Nomes de esquema, tema e perfil definidos por um conjunto de arquivos relativos a $XDG_DATA_HOME."""
    items = list(paths)
    return NameSets(
        color_schemes=frozenset(
            p.removeprefix("color-schemes/").removesuffix(".colors")
            for p in items
            if p.startswith("color-schemes/") and p.endswith(".colors") and p.count("/") == 1
        ),
        desktop_themes=frozenset(
            p.split("/")[2] for p in items if p.startswith("plasma/desktoptheme/") and p.count("/") >= 3
        ),
        konsole_profiles=frozenset(
            p.removeprefix("konsole/") for p in items if p.startswith("konsole/") and p.endswith(".profile")
        ),
        global_themes=frozenset(
            p.split("/")[2] for p in items if p.startswith("plasma/look-and-feel/") and p.count("/") >= 3
        ),
    )


def _single(values: frozenset[str], what: str, mode: str) -> str:
    if len(values) != 1:
        raise InstallError(f"build/{mode}: esperado exatamente um {what}, encontrado(s) {sorted(values)}")
    return check_name(next(iter(values)))


def _names(files: Iterable[str], mode: str) -> Names:
    found = names_in(files)
    return Names(
        color_scheme=_single(found.color_schemes, "esquema de cores", mode),
        desktop_theme=_single(found.desktop_themes, "tema do Plasma", mode),
        konsole_profile=_single(found.konsole_profiles, "perfil do Konsole", mode),
        global_theme=_single(found.global_themes, "tema global", mode),
    )


def load_artifacts(build_dir: Path) -> Artifacts:
    """Lê `build/` e confere cada arquivo com o sha256 do manifesto do gerador."""
    hint = "rode `make build` (ou `python -m matiz build`) e tente de novo"
    manifest = read_manifest(build_dir)
    if manifest is None:
        raise InstallError(f"{build_dir}: sem manifest.json; {hint}")
    files: dict[str, dict[str, bytes]] = {mode: {} for mode in MODES}
    for key, digest in sorted(manifest.items()):
        mode, _, path = key.partition("/")
        if mode not in files or not path:
            raise InstallError(f"{build_dir}: entrada inesperada no manifesto: {key}")
        source = build_dir / key
        if source.is_symlink() or not source.is_file():
            raise InstallError(f"{source}: ausente; {hint}")
        data = source.read_bytes()
        if sha256(data) != digest:
            raise InstallError(f"{source}: difere do manifesto (editado à mão?); {hint}")
        if component_of(path) is not None or path.startswith(INSTALLER_DATA):
            files[mode][path] = data
    for mode, mode_files in files.items():
        if not mode_files:
            raise InstallError(f"{build_dir}: modo {mode} ausente; {hint}")
    return Artifacts(files=files, names={mode: _names(files[mode], mode) for mode in MODES})
