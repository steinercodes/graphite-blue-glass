"""Artefatos validados de `build/` e os componentes instaláveis.

O layout de `build/<modo>/` espelha $XDG_DATA_HOME: `color-schemes/`, `konsole/`,
`plasma/desktoptheme/`. Os dois modos são instalados juntos, para que trocar de
modo seja só reaplicar nomes; quando um caminho existe nos dois modos (o perfil
do Konsole), vale o do modo ativo.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from gbg.build import read_manifest
from gbg_install.backup import sha256
from gbg_install.errors import InstallError
from gbg_install.kde import check_name
from gbg_install.state import MODES


@dataclass(frozen=True)
class Component:
    id: str
    title: str
    prefix: str


COMPONENTS = (
    Component("color-scheme", "Esquema de cores", "color-schemes/"),
    Component("plasma-theme", "Tema do Plasma", "plasma/desktoptheme/"),
    Component("konsole", "Konsole (esquema e perfil)", "konsole/"),
)
COMPONENT_IDS = tuple(component.id for component in COMPONENTS)
# Gerados, mas não instalados.
NOT_INSTALLED = ("preview/",)


@dataclass(frozen=True)
class Names:
    color_scheme: str
    desktop_theme: str
    konsole_profile: str


def component_of(path: str) -> Component | None:
    for component in COMPONENTS:
        if path.startswith(component.prefix):
            return component
    if path.startswith(NOT_INSTALLED):
        return None
    raise InstallError(f"build: {path} não pertence a nenhum componente instalável; atualize o instalador")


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
    )


def load_artifacts(build_dir: Path) -> Artifacts:
    """Lê `build/` e confere cada arquivo com o sha256 do manifesto do gerador."""
    hint = "rode `make build` (ou `python -m gbg build`) e tente de novo"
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
        if component_of(path) is not None:
            files[mode][path] = data
    for mode, mode_files in files.items():
        if not mode_files:
            raise InstallError(f"{build_dir}: modo {mode} ausente; {hint}")
    return Artifacts(files=files, names={mode: _names(files[mode], mode) for mode in MODES})
