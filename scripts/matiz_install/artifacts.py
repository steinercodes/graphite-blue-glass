"""Artefatos validados de `build/` e os componentes instaláveis.

O build traz um ou mais temas (ADR 0018), cada um em `build/<tema>/`, com um `theme.json` (pasta,
nome e id) e uma pasta por modo. O layout de `build/<tema>/<modo>/` espelha $XDG_DATA_HOME:
`color-schemes/`, `konsole/`,
`plasma/desktoptheme/`, `plasma/look-and-feel/`, `plasma/plasmoids/`, `icons/`,
`themes/` (Kvantum), `vitral/`, `wallpapers/` e `fonts/`. A exceção é `home/`, relativo ao
$HOME: o tema de cursores vai para `~/.icons/`, o único lugar de usuário em que o
`plasma-apply-cursortheme` e as Configurações procuram cursores (ADR 0015). Os dois modos são instalados
juntos, para que trocar de modo seja só reaplicar nomes; quando um caminho existe nos dois
modos (o perfil do Konsole e os widgets), vale o do modo ativo.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from matiz.build import MANIFEST, THEME_INFO, read_manifest
from matiz.errors import MatizError
from matiz.i18n import N_, _
from matiz.tokens import DISPLAY_NAME, IDENT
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
    # Caminhos sob os prefixos que são de outro componente.
    excludes: tuple[str, ...] = ()

    def owns(self, path: str) -> bool:
        return path.startswith(self.prefixes) and not path.startswith(self.excludes)


COMPONENTS = (
    Component("color-scheme", N_("Esquema de cores"), ("color-schemes/",)),
    Component("plasma-theme", N_("Tema do Plasma"), ("plasma/desktoptheme/",)),
    Component("konsole", N_("Konsole (esquema e perfil)"), ("konsole/",)),
    # O tema de ícones tem o id do tema; `icons/hicolor/` (o ícone do lançador) é do global-theme.
    Component("icons", N_("Ícones de pastas e lixeira"), ("icons/",), excludes=("icons/hicolor/",)),
    Component("cursors", N_("Cursores"), ("home/.icons/",)),
    Component("wallpaper", N_("Papel de parede Noite na serra"), ("wallpapers/",)),
    Component("kvantum", N_("Estilo Kvantum dos aplicativos Qt"), ("themes/",)),
    # O tema do Vitral (ADR 0014): só o do modo ativo; trocar de modo o regrava, e o Vitral
    # aberto recarrega sozinho.
    Component("vitral", N_("Tema do gerenciador de arquivos Vitral"), ("vitral/",)),
    # O tema das Configurações do Matiz (ADR 0020), como o do Vitral: só o do modo ativo.
    Component("settings", N_("Tema das Configurações do Matiz"), ("matiz-settings/",)),
    Component(
        "global-theme",
        N_("Tema global (layout, widgets e ícone do lançador)"),
        ("plasma/look-and-feel/", "plasma/plasmoids/", "icons/hicolor/"),
    ),
    Component("fonts", N_("Fontes Inter e JetBrains Mono"), ("fonts/",)),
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
        if component.owns(path):
            return component
    if path.startswith(NOT_INSTALLED):
        return None
    raise InstallError(
        _("build: {path} não pertence a nenhum componente instalável; atualize o instalador").format(path=path)
    )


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
class ThemeInfo:
    slug: str
    name: str
    id: str


@dataclass(frozen=True)
class Artifacts:
    files: dict[str, dict[str, bytes]]
    names: dict[str, Names]
    theme: ThemeInfo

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
        raise InstallError(
            _("{folder}: esperado exatamente um {what}, encontrado(s) {found}").format(
                folder=f"build/<tema>/{mode}", what=_(what), found=sorted(values)
            )
        )
    return check_name(next(iter(values)))


def _names(files: Iterable[str], mode: str) -> Names:
    found = names_in(files)
    return Names(
        color_scheme=_single(found.color_schemes, N_("esquema de cores"), mode),
        desktop_theme=_single(found.desktop_themes, N_("tema do Plasma"), mode),
        konsole_profile=_single(found.konsole_profiles, N_("perfil do Konsole"), mode),
        global_theme=_single(found.global_themes, N_("tema global"), mode),
    )


HINT = N_("rode `make build` (ou `python -m matiz build`) e tente de novo")


def _no_links(build_dir: Path, key: str) -> Path:
    """O arquivo do build, recusando links simbólicos em qualquer nível abaixo de `build_dir`.

    O `matiz-system` roda como root e lê o build de uma pasta do usuário: um link poderia levá-lo a
    ler outro arquivo (ou um FIFO, que travaria a leitura).
    """
    current = build_dir
    for part in PurePosixPath(key).parts:
        current = current / part
        if current.is_symlink():
            raise InstallError(_("{path}: link simbólico no build; {hint}").format(path=current, hint=_(HINT)))
    return current


def _manifest(build_dir: Path) -> dict[str, str]:
    path = _no_links(build_dir, MANIFEST)
    if path.exists() and not path.is_file():
        raise InstallError(_("{path}: não é um arquivo; {hint}").format(path=path, hint=_(HINT)))
    try:
        manifest = read_manifest(build_dir)
    except InstallError:
        raise
    except MatizError as exc:
        # Manifesto ilegível ou alheio: erro do build, com a mesma orientação dos outros.
        raise InstallError(_("{error}; {hint}").format(error=exc, hint=_(HINT))) from None
    except OSError as exc:
        raise InstallError(
            _("{path}: não foi possível ler ({error}); {hint}").format(
                path=path, error=exc.strerror or exc, hint=_(HINT)
            )
        ) from None
    if manifest is None:
        raise InstallError(_("{path}: sem manifest.json; {hint}").format(path=build_dir, hint=_(HINT)))
    if any(key.partition("/")[0] in MODES for key in manifest):
        raise InstallError(
            _("{path}: build de antes dos temas (sem build/<tema>/); {hint}").format(path=build_dir, hint=_(HINT))
        )
    return manifest


def _read_checked(build_dir: Path, key: str, digest: str) -> bytes:
    source = _no_links(build_dir, key)
    if not source.is_file():
        raise InstallError(_("{path}: ausente; {hint}").format(path=source, hint=_(HINT)))
    data = source.read_bytes()
    if sha256(data) != digest:
        raise InstallError(_("{path}: difere do manifesto (editado à mão?); {hint}").format(path=source, hint=_(HINT)))
    return data


def _theme_info(build_dir: Path, slug: str, data: bytes) -> ThemeInfo:
    try:
        info = json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InstallError(
            _("{path}: ilegível ({error}); {hint}").format(path=build_dir / slug / THEME_INFO, error=exc, hint=_(HINT))
        ) from None
    if (
        not isinstance(info, dict)
        or info.get("slug") != slug
        or not isinstance(info.get("name"), str)
        or DISPLAY_NAME.fullmatch(info["name"]) is None
        or not isinstance(info.get("id"), str)
        or IDENT.fullmatch(info["id"]) is None
    ):
        raise InstallError(_("{path}: inválido; {hint}").format(path=build_dir / slug / THEME_INFO, hint=_(HINT)))
    return ThemeInfo(slug, info["name"], check_name(info["id"]))


def build_themes(build_dir: Path) -> list[ThemeInfo]:
    """Os temas de um build, conferidos com o manifesto."""
    manifest = _manifest(build_dir)
    infos = []
    for key, digest in sorted(manifest.items()):
        slug, _sep, rest = key.partition("/")
        if rest == THEME_INFO:
            infos.append(_theme_info(build_dir, slug, _read_checked(build_dir, key, digest)))
    return infos


def load_artifacts(build_dir: Path, theme: str) -> Artifacts:
    """Lê um tema do build e confere cada arquivo com o sha256 do manifesto do gerador."""
    manifest = _manifest(build_dir)
    prefix = f"{theme}/"
    entries = {key.removeprefix(prefix): digest for key, digest in manifest.items() if key.startswith(prefix)}
    if THEME_INFO not in entries:
        found = sorted({key.partition("/")[0] for key in manifest})
        raise InstallError(
            _("{path}: o tema {theme!r} não está no build (temas: {themes}); {hint}").format(
                path=build_dir, theme=theme, themes=", ".join(found), hint=_(HINT)
            )
        )
    info = _theme_info(build_dir, theme, _read_checked(build_dir, prefix + THEME_INFO, entries.pop(THEME_INFO)))
    files: dict[str, dict[str, bytes]] = {mode: {} for mode in MODES}
    for key, digest in sorted(entries.items()):
        mode, _sep, path = key.partition("/")
        if mode not in files or not path:
            raise InstallError(
                _("{path}: entrada inesperada no manifesto: {entry}").format(path=build_dir, entry=f"{prefix}{key}")
            )
        data = _read_checked(build_dir, prefix + key, digest)
        if component_of(path) is not None or path.startswith(INSTALLER_DATA):
            files[mode][path] = data
    for mode, mode_files in files.items():
        if not mode_files:
            raise InstallError(
                _("{path}: modo {mode} do tema {theme} ausente; {hint}").format(
                    path=build_dir, mode=mode, theme=theme, hint=_(HINT)
                )
            )
    return Artifacts(files=files, names={mode: _names(files[mode], mode) for mode in MODES}, theme=info)
