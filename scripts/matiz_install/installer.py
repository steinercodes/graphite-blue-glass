"""Operações do instalador: doctor, status, backup, install/mode, layout, restore e uninstall.

Toda operação que altera algo segue o mesmo roteiro: ler o estado, montar o plano
inteiro (recusando conflitos antes de qualquer escrita), mostrar o plano, pedir
confirmação, fazer backup e só então alterar arquivos e aplicar na sessão.
"""

from __future__ import annotations

import configparser
import dataclasses
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from functools import partial
from pathlib import Path, PurePosixPath
from typing import TextIO

from matiz.fsutil import atomic_write
from matiz.themes import DEFAULT_THEME
from matiz_install import identity
from matiz_install.artifacts import (
    COMPONENT_IDS,
    COMPONENTS,
    Artifacts,
    Component,
    NameSets,
    build_themes,
    component_of,
    load_artifacts,
    location_of,
    names_in,
    other_mode,
    package_of,
)
from matiz_install.available import Available
from matiz_install.backup import (
    CONFIG_FILES,
    Backup,
    Entry,
    backups_dir,
    config_locations,
    create_backup,
    current_matches,
    list_backups,
    load_backup,
    restore_entry,
    sha256,
)
from matiz_install.errors import InstallError
from matiz_install.kde import (
    DEFAULT_DESKTOP_THEME,
    LAUNCH_ACTION,
    LAYOUT_TOOLS,
    REQUIRED_TOOLS,
    SHELL_SERVICE,
    ActiveNames,
    Kde,
    KeySequence,
)
from matiz_install.paths import Location, Roots
from matiz_install.state import (
    IN_PROGRESS,
    INSTALLED,
    MODES,
    Previous,
    State,
    load_state,
    locked,
    remove_state,
    save_state,
)

VERIFIED_PLASMA = "6.8.4"
# Esquema de cores de fábrica do Plasma: o destino quando o esquema anterior não existe mais.
DEFAULT_COLOR_SCHEME = "BreezeLight"
# Campos do registro que o `install` define; os demais são de outros comandos e passam como estão.
INSTALL_FIELDS = frozenset(
    {"status", "mode", "components", "previous", "files", "created_dirs", "replaced", "backups", "theme"}
)

# Configuração dos painéis e widgets: o plasmashell a mantém em memória e a grava ao sair.
LAYOUT_FILES = (
    Location("config", "plasma-org.kde.plasma.desktop-appletsrc"),
    Location("config", "plasmashellrc"),
)
# Marcadores impressos pelo script de layout (src/plasma/look-and-feel/layout.js.in).
LAYOUT_DONE = "graphite-blue: layout aplicado"
LAYOUT_CLEARED = "graphite-blue: área de trabalho limpa"
LAYOUT_FAILED = "graphite-blue: erro: "
# Prefixo da primeira passada do script, que só remove os widgets da área de trabalho.
LAYOUT_CLEAR_ONLY = "var gbgClearOnly = true;\n"
FONTS_DIR = "fonts/GraphiteBlue"
FONT_SETTINGS = "installer/fonts.kconfig"
# Chaves de fonte do kdeglobals que `fonts apply` pode gravar, na ordem.
FONT_KEYS = (
    ("General", "font"),
    ("General", "menuFont"),
    ("General", "toolBarFont"),
    ("General", "smallestReadableFont"),
    ("General", "fixed"),
    ("WM", "activeFont"),
)
DECORATION_SETTINGS = "installer/decoration.kconfig"
# Chaves que `decoration apply` pode gravar, na ordem: (arquivo, grupo, chave).
DECORATION_KEYS = (
    ("breezerc", "Windeco", "TitleAlignment"),
    ("breezerc", "Windeco", "ButtonSize"),
    ("breezerc", "Common", "OutlineEnabled"),
    ("kwinrc", "org.kde.kdecoration2", "library"),
    ("kwinrc", "org.kde.kdecoration2", "theme"),
    ("kwinrc", "org.kde.kdecoration2", "BorderSize"),
    ("kwinrc", "org.kde.kdecoration2", "BorderSizeAuto"),
)
DOLPHIN_SETTINGS = "installer/dolphin.kconfig"
# Chaves que `dolphin apply` pode gravar; grupos aninhados na forma do arquivo, "A][B".
DOLPHIN_KEYS = (
    ("dolphinrc", "General", "ShowStatusBar"),
    ("dolphinrc", "IconsMode", "MaximumTextLines"),
    ("dolphinrc", "IconsMode", "IconSize"),
    ("dolphinrc", "IconsMode", "PreviewSize"),
    ("dolphinrc", "MainWindow][Toolbar mainToolBar", "ToolButtonStyle"),
)
STYLE_SETTINGS = "installer/style.kconfig"
# Chaves que `style apply` pode gravar. A última depende do modo: a troca de modo a regrava.
STYLE_KEYS = (
    ("kdeglobals", "KDE", "widgetStyle"),
    ("kdeglobals", "Icons", "Theme"),
    ("Kvantum/kvantum.kvconfig", "General", "theme"),
)
STYLE_MODE_KEYS = (("Kvantum/kvantum.kvconfig", "General", "theme"),)
SPLASH_SETTINGS = "installer/splash.kconfig"
# Chaves que `splash apply` pode gravar. O tema é o tema global do modo: a troca de modo o regrava.
SPLASH_KEYS = (
    ("ksplashrc", "KSplash", "Engine"),
    ("ksplashrc", "KSplash", "Theme"),
)
SPLASH_MODE_KEYS = (("ksplashrc", "KSplash", "Theme"),)
SPLASH_TOOL = "ksplashqml"
# O pacote kvantum traz o plugin de estilo e este programa; o plugin não tem comando próprio.
KVANTUM_TOOL = "kvantummanager"
# Chaves que apontam para um pacote do tema e que a troca de tema reaponta quando a sessão usa o do
# tema que sai: (componente, chave, conjunto `apply` que já a regrava, se aplicado).
LOOSE_THEME_KEYS = (
    ("icons", ("kdeglobals", "Icons", "Theme"), "style"),
    ("kvantum", ("Kvantum/kvantum.kvconfig", "General", "theme"), "style"),
    ("global-theme", ("ksplashrc", "KSplash", "Theme"), "splash"),
    ("global-theme", ("kdeglobals", "KDE", "LookAndFeelPackage"), None),
)
VITRAL_SETTINGS = "installer/vitral.kconfig"
VITRAL_KEYS = (("mimeapps.list", "Default Applications", "inode/directory"),)
VITRAL_DESKTOP = "org.graphiteblue.vitral.desktop"
# Em $XDG_DATA_HOME, que vem antes de /usr/share: o dbus-broker e o dbus-daemon ficam com o
# primeiro arquivo de um nome, então este passa à frente do serviço do Dolphin.
VITRAL_SERVICE = "dbus-1/services/org.graphiteblue.vitral.FileManager1.service"
# Marca do serviço D-Bus criado por `vitral apply`: só um arquivo com ela é trocado ou removido.
# Registro de antes dos temas (ADR 0018): o Graphite Blue de antes, que o build não tem mais.
LEGACY_THEME = (
    "o registro é de antes dos temas do Matiz, com o Graphite Blue; rode `install --mode <modo>` para trocá-lo "
    f"pelo tema {DEFAULT_THEME} (o desfazer, `revert` e `uninstall`, funciona sem isso). Nada foi alterado."
)
LEGACY_THEME_NAME = "Graphite Blue"
SERVICE_HEADER = "# Criado por matiz-install (`vitral apply`); `vitral revert` e `uninstall` o removem.\n"
# A marca de antes do Matiz (ADR 0017), que continua nos serviços já criados.
LEGACY_SERVICE_HEADERS = ("# Criado por gbg-install (`vitral apply`); `vitral revert` e `uninstall` o removem.\n",)
# Caminho do programa no Exec= do serviço: absoluto, sem espaços nem aspas.
SAFE_EXEC = re.compile(r"/[A-Za-z0-9._/+-]+")
# Atalho de abrir o gerenciador de arquivos: no Plasma 6.8.4 vem do .desktop do Dolphin
# (`X-KDE-Shortcuts=Meta+E`). `vitral apply` o passa ao Vitral pelo kglobalaccel.
META_E: KeySequence = (0x10000000 | 0x45, 0, 0, 0)  # Qt::META | Qt::Key_E
SHORTCUT_TOOL = "busctl"
DOCK_POSITIONS = {"bottom": "embaixo", "left": "à esquerda", "right": "à direita"}

CREATE = "criar"
UPDATE = "atualizar"
UNCHANGED = "idêntico"
ADOPT = "preexistente idêntico: manter (com backup)"
REPLACE = "preexistente: substituir (original no backup)"
OVERWRITE = "instalado e editado: sobrescrever (editado no backup)"
REMOVE = "remover (não faz mais parte do tema)"
ABANDON = "editado e fora do tema: deixar como está, sem gerenciar"
_WRITES = {CREATE, UPDATE, REPLACE, OVERWRITE}
_BACKUP = {ADOPT, REPLACE, OVERWRITE}
_PREEXISTING = {ADOPT, REPLACE}

ALREADY_ACTIVE = (
    "um tema do Matiz já está aplicado, mas não foi instalado por este instalador; "
    "o estado anterior não pode ser registrado. Volte ao tema anterior (por exemplo, em Configurações "
    "do Sistema) e remova as cópias manuais antes de instalar. Nada foi alterado."
)


@dataclass(frozen=True)
class SettingsSet:
    """Chaves de configuração que um comando `<name> apply` grava e `<name> revert` desfaz.

    Os valores vêm de um arquivo gerado (installer/*.kconfig, seções "arquivo:grupo").
    Os anteriores ficam no registro, no campo de mesmo nome (`State.decoration`, `State.dolphin`).
    """

    name: str
    build_file: str
    keys: tuple[tuple[str, str, str], ...]
    label: str  # "Decoração": início das linhas de `uninstall`
    applying: str  # título do plano de `apply`
    applied: str
    reverted: str
    status: str  # linha de `status` quando aplicado
    reconfigure_kwin: bool  # o KWin precisa reler (decoração das janelas)
    components: tuple[str, ...] = ()  # componentes que precisam estar instalados
    tools: tuple[str, ...] = ()  # programas que precisam existir
    tools_source: str = ""  # de onde vêm esses programas
    tools_fix: str = ""  # o que fazer quando faltam
    mode_keys: tuple[tuple[str, str, str], ...] = ()  # chaves regravadas na troca de modo
    desktop_file: str = ""  # .desktop que precisa estar instalado (nas pastas applications do XDG)
    dbus_service: str = ""  # arquivo de serviço D-Bus criado (relativo a $XDG_DATA_HOME) e removido no revert
    # Atalho global de iniciar (META_E) passado de `shortcut_from` para `shortcut_to` (nomes de .desktop).
    shortcut_from: str = ""
    shortcut_to: str = ""
    shortcut_name: str = ""  # nome do aplicativo de destino na página de atalhos
    # Arquivo instalado (relativo a $XDG_DATA_HOME) de que a configuração depende, conferido pelo
    # sha256; `{value}` vira o valor que `required_key` vai receber (o pacote escolhido).
    required_file: str = ""
    required_key: tuple[str, str, str] | None = None
    # Chaves cujo valor anterior é um tema que pode ter sumido da máquina (`Available.check`): no
    # revert, um tema que não existe mais vira "remover a chave", o padrão do Plasma.
    availability: tuple[tuple[tuple[str, str, str], str], ...] = ()

    @property
    def shortcut_entries(self) -> tuple[str, ...]:
        """Chaves do registro com os atalhos anteriores; o destino primeiro, para o revert liberar a tecla antes."""
        if not self.shortcut_to:
            return ()
        return tuple(f"kglobalaccel/{desktop}/{LAUNCH_ACTION}" for desktop in (self.shortcut_to, self.shortcut_from))


DECORATION = SettingsSet(
    name="decoration",
    build_file=DECORATION_SETTINGS,
    keys=DECORATION_KEYS,
    label="Decoração",
    applying="Usar a decoração Breeze do tema nas janelas:",
    applied="Concluído: decoração aplicada.",
    reverted="Concluído: decoração anterior restaurada.",
    status="Decoração: Breeze do tema; `decoration revert` volta à anterior.",
    reconfigure_kwin=True,
)
DOLPHIN = SettingsSet(
    name="dolphin",
    build_file=DOLPHIN_SETTINGS,
    keys=DOLPHIN_KEYS,
    label="Dolphin",
    applying="Usar os ajustes do tema no Dolphin (valem ao reabrir as janelas do Dolphin):",
    applied="Concluído: ajustes do Dolphin aplicados.",
    reverted="Concluído: ajustes anteriores do Dolphin restaurados.",
    status="Dolphin: ajustes do tema; `dolphin revert` volta aos anteriores.",
    reconfigure_kwin=False,
)
STYLE = SettingsSet(
    name="style",
    build_file=STYLE_SETTINGS,
    keys=STYLE_KEYS,
    label="Estilo",
    applying="Usar o estilo Kvantum e os ícones do tema (valem ao reabrir os aplicativos):",
    applied="Concluído: estilo e ícones aplicados. Reabra os aplicativos (o Dolphin, por exemplo) para ver.",
    reverted="Concluído: estilo e ícones anteriores restaurados; valem ao reabrir os aplicativos.",
    status="Estilo: Kvantum com o tema do modo e ícones do tema; `style revert` volta aos anteriores.",
    reconfigure_kwin=False,
    components=("icons", "kvantum"),
    tools=(KVANTUM_TOOL,),
    availability=(
        (("kdeglobals", "Icons", "Theme"), "icon-theme"),
        (("Kvantum/kvantum.kvconfig", "General", "theme"), "kvantum-theme"),
    ),
    tools_source="pacote kvantum",
    tools_fix="instale-o pelo gerenciador de pacotes e tente de novo",
    mode_keys=STYLE_MODE_KEYS,
)
VITRAL = SettingsSet(
    name="vitral",
    build_file=VITRAL_SETTINGS,
    keys=VITRAL_KEYS,
    label="Gerenciador de arquivos",
    applying='Usar o Vitral como gerenciador de arquivos padrão (pastas e "mostrar na pasta" dos aplicativos):',
    applied="Concluído: o Vitral é o gerenciador de arquivos padrão.",
    reverted="Concluído: o gerenciador de arquivos anterior voltou a ser o padrão.",
    status="Gerenciador de arquivos: Vitral; `vitral revert` volta ao anterior.",
    reconfigure_kwin=False,
    components=("vitral",),
    tools=("vitral",),
    tools_source="o próprio Vitral",
    tools_fix="compile e instale com `make vitral vitral-install` (~/.local/bin precisa estar no PATH)",
    desktop_file=VITRAL_DESKTOP,
    dbus_service=VITRAL_SERVICE,
    shortcut_from="org.kde.dolphin.desktop",
    shortcut_to=VITRAL_DESKTOP,
    shortcut_name="Vitral",
)
SPLASH = SettingsSet(
    name="splash",
    build_file=SPLASH_SETTINGS,
    keys=SPLASH_KEYS,
    label="Tela de abertura",
    applying="Usar a tela de abertura do tema (aparece no próximo login):",
    applied="Concluído: tela de abertura aplicada; aparece no próximo login.",
    reverted="Concluído: tela de abertura anterior restaurada.",
    status="Tela de abertura: a do tema; `splash revert` volta à anterior.",
    reconfigure_kwin=False,
    components=("global-theme",),
    tools=(SPLASH_TOOL,),
    tools_source="pacote plasma-workspace",
    tools_fix="instale o plasma-workspace pelo gerenciador de pacotes e tente de novo",
    mode_keys=SPLASH_MODE_KEYS,
    required_file="plasma/look-and-feel/{value}/contents/splash/Splash.qml",
    required_key=("ksplashrc", "KSplash", "Theme"),
    availability=((("ksplashrc", "KSplash", "Theme"), "splash-theme"),),
)
SETTINGS_SETS = {s.name: s for s in (DECORATION, DOLPHIN, STYLE, VITRAL, SPLASH)}


@dataclass(frozen=True)
class RevertPlan:
    """O que o revert de um conjunto vai fazer, validado antes de qualquer mudança."""

    shortcuts: dict[str, list[KeySequence]]
    foreign_service: bool  # o serviço D-Bus foi trocado por outro arquivo: fica como está
    # Valores a gravar ("arquivo/grupo/chave" -> valor; None = remover a chave): os do registro, com
    # os temas que sumiram da máquina trocados pelo padrão.
    values: dict[str, str | None]
    missing: list[str]  # avisos do plano: o que sumiu e para onde volta


@dataclass(frozen=True)
class FileChange:
    path: str
    action: str
    data: bytes | None = None

    @property
    def writes(self) -> bool:
        return self.action in _WRITES

    @property
    def backup(self) -> bool:
        return self.action in _BACKUP

    @property
    def preexisting(self) -> bool:
        return self.action in _PREEXISTING


@dataclass(frozen=True)
class Step:
    description: str
    run: Callable[[], None]


def dock_script(position: str) -> str:
    """Move o dock (o painel com o dock próprio ou, em layouts antigos, a lista de tarefas) para outra borda."""
    if position not in DOCK_POSITIONS:
        raise InstallError(f"posição do dock desconhecida: {position!r}")
    return (
        "var moved = 0;\n"
        "panels().forEach(function (panel) {\n"
        '    var docks = panel.widgets("org.graphiteblue.dock").length\n'
        '        + panel.widgets("org.kde.plasma.icontasks").length;\n'
        '    if (panel.location !== "top" && docks > 0) {\n'
        f"        panel.location = {json.dumps(position)};\n"
        "        moved += 1;\n"
        "    }\n"
        "});\n"
        'print("graphite-blue: dock " + moved);\n'
    )


def _key_sequence(value: object) -> KeySequence:
    """Uma sequência guardada no registro (lista de quatro inteiros)."""
    if not (isinstance(value, list) and len(value) == 4 and all(type(k) is int for k in value)):
        raise InstallError(f"registro: atalho inválido: {value!r}; nada foi alterado")
    return (value[0], value[1], value[2], value[3])


def _stored_keys(value: str | None) -> list[KeySequence]:
    """Atalhos guardados no registro, em JSON; um registro corrompido é recusado antes de qualquer mudança."""
    try:
        stored = json.loads(value or "[]")
    except ValueError:
        raise InstallError(f"registro: atalhos ilegíveis: {value!r}; nada foi alterado") from None
    if not isinstance(stored, list):
        raise InstallError(f"registro: atalhos ilegíveis: {value!r}; nada foi alterado")
    return [_key_sequence(seq) for seq in stored]


def _describe_keys(value: str | None) -> str:
    keys = _stored_keys(value)
    if not keys:
        return "nenhum atalho"
    names = ["Meta+E" if seq == META_E else f"sequência {list(seq)}" for seq in keys]
    return ", ".join(names)


def _uses(active: ActiveNames, ours: NameSets) -> bool:
    return (
        active.color_scheme in ours.color_schemes
        or active.desktop_theme in ours.desktop_themes
        or active.konsole_profile in ours.konsole_profiles
    )


class Installer:
    def __init__(
        self,
        roots: Roots,
        kde: Kde,
        build_dir: Path,
        out: TextIO,
        confirm: Callable[[str], bool],
        env: Mapping[str, str] | None = None,
        theme: str | None = None,
    ) -> None:
        self.roots = roots
        self.kde = kde
        self.build_dir = build_dir
        self.out = out
        self.confirm = confirm
        self.env = env or {}
        self.available = Available.from_env(roots, self.env)
        # O tema pedido em `install --theme`; sem ele, fica o instalado (ADR 0018).
        self.theme = theme
        # Durante o `install`, o build do tema que está sendo instalado.
        self._installing: Artifacts | None = None

    def _theme_artifacts(self, state: State) -> Artifacts:
        """O build do tema instalado (ou do que está sendo instalado): configurações e layout vêm dele."""
        if self._installing is not None:
            return self._installing
        if state.theme is None:
            raise InstallError(LEGACY_THEME)
        return load_artifacts(self.build_dir, state.theme)

    # --- utilitários -------------------------------------------------------

    def _say(self, text: str = "") -> None:
        print(text, file=self.out)

    def _data(self, path: str) -> Path:
        """Arquivo instalado de um caminho do build (em $XDG_DATA_HOME, ou em $HOME para `home/…`)."""
        return self.roots.locate(location_of(path))

    def _show(self, path: str) -> str:
        return self.roots.display(location_of(path))

    def _folder(self, relative: str) -> Path:
        """Pasta de um caminho do build; as pastas criadas pelo instalador ficam registradas assim."""
        location = location_of(relative)
        return self.roots.base(location.root) / location.path

    def _require_tools(self, names: Sequence[str] = REQUIRED_TOOLS) -> None:
        missing = self.kde.missing_tools(names)
        if missing:
            raise InstallError(f"ferramentas do KDE ausentes: {', '.join(missing)}; nada foi alterado")

    def _lock(self, dry_run: bool) -> AbstractContextManager[None]:
        """Simulações só leem: não criam nem a pasta de estado."""
        return nullcontext() if dry_run else locked(self.roots)

    def _gate(self, dry_run: bool) -> int | None:
        """`None` para seguir; senão, o código de saída."""
        if dry_run:
            self._say("Simulação: nada foi alterado.")
            return 0
        if not self.confirm("Continuar?"):
            self._say("Cancelado: nada foi alterado.")
            return 1
        return None

    def _prune(self, created: list[str]) -> list[str]:
        """Remove, das mais fundas para as mais rasas, as pastas criadas pelo instalador que ficaram vazias."""
        kept = []
        for relative in sorted(created, key=lambda p: p.count("/"), reverse=True):
            directory = self._folder(relative)
            if directory.is_dir() and not directory.is_symlink() and not any(directory.iterdir()):
                directory.rmdir()
            elif directory.exists():
                kept.append(relative)
        return sorted(kept)

    # --- install / mode ----------------------------------------------------

    def _select(self, components: Sequence[str] | None, state: State | None) -> list[str]:
        if components:
            unknown = sorted(set(components) - set(COMPONENT_IDS))
            if unknown:
                raise InstallError(
                    f"componentes desconhecidos: {', '.join(unknown)} (válidos: {', '.join(COMPONENT_IDS)})"
                )
            selected = [c for c in COMPONENT_IDS if c in components]
        else:
            selected = list(state.components) if state else list(COMPONENT_IDS)
        if state and not set(state.components) <= set(selected):
            raise InstallError("para retirar componentes, use `uninstall` e instale de novo; nada foi alterado")
        return selected

    def _file_changes(
        self, desired: Mapping[str, bytes], state: State | None, *, replace_existing: bool, force: bool
    ) -> tuple[list[FileChange], list[str]]:
        owned = state.files if state else {}
        changes: list[FileChange] = []
        blocked: list[str] = []
        for path in sorted(desired):
            data = desired[path]
            target = self._data(path)
            if not target.exists():
                changes.append(FileChange(path, CREATE, data))
                continue
            current = sha256(target.read_bytes())
            if current == sha256(data):
                changes.append(FileChange(path, UNCHANGED if path in owned else ADOPT))
            elif owned.get(path) == current:
                changes.append(FileChange(path, UPDATE, data))
            elif path in owned:
                if force:
                    changes.append(FileChange(path, OVERWRITE, data))
                else:
                    blocked.append(
                        f"{self._show(path)}: foi editado depois da instalação; use --force para sobrescrever"
                    )
            elif replace_existing:
                changes.append(FileChange(path, REPLACE, data))
            else:
                blocked.append(
                    f"{self._show(path)}: já existe e não foi instalado pelo Matiz; "
                    "use --replace-existing (o original vai para o backup e volta no uninstall)"
                )
        for path in sorted(set(owned) - set(desired)):
            target = self._data(path)
            if target.exists():
                same = sha256(target.read_bytes()) == owned[path]
                changes.append(FileChange(path, REMOVE if same else ABANDON))
        return changes, blocked

    def _apply_steps(
        self, what: str, target: str, sibling: str, active: str | None, changed: bool, apply: Callable[[str], None]
    ) -> list[Step]:
        if active != target:
            return [Step(f"aplicar {what} {target} (atual: {active or 'nenhum'})", partial(apply, target))]
        if not changed:
            return []

        # As ferramentas do Plasma ignoram um nome já aplicado: passar pelo outro modo força a releitura.
        def reapply() -> None:
            apply(sibling)
            apply(target)

        return [Step(f"reaplicar {what} {target} (passando por {sibling} para recarregar)", reapply)]

    def _activation(
        self, mode: str, selected: Sequence[str], artifacts: Artifacts, active: ActiveNames, written: set[str]
    ) -> list[Step]:
        names, other = artifacts.names[mode], artifacts.names[other_mode(mode)]
        steps: list[Step] = []
        if "color-scheme" in selected:
            changed = f"color-schemes/{names.color_scheme}.colors" in written
            steps += self._apply_steps(
                "esquema de cores",
                names.color_scheme,
                other.color_scheme,
                active.color_scheme,
                changed,
                self.kde.apply_color_scheme,
            )
        if "plasma-theme" in selected:
            prefix = f"plasma/desktoptheme/{names.desktop_theme}/"
            steps += self._apply_steps(
                "tema do Plasma",
                names.desktop_theme,
                other.desktop_theme,
                active.desktop_theme,
                any(path.startswith(prefix) for path in written),
                self.kde.apply_desktop_theme,
            )
        if (
            "fonts" in selected
            and any(path.startswith("fonts/") for path in written)
            and self.kde.runner.which("fc-cache")
        ):
            folder = self.roots.data / FONTS_DIR
            steps.append(Step("atualizar o cache de fontes (fc-cache)", partial(self.kde.refresh_fonts, str(folder))))
        if "konsole" in selected and active.konsole_profile != names.konsole_profile:
            profile = names.konsole_profile
            steps.append(
                Step(
                    f"definir {profile} como perfil padrão do Konsole (vale para novas janelas)",
                    partial(self.kde.write, "konsolerc", "Desktop Entry", "DefaultProfile", profile),
                )
            )
        return steps

    def _mode_settings_steps(self, state: State, mode: str, reapply: bool = False) -> list[Step]:
        """Regrava as chaves dependentes do modo (o tema do Kvantum) que não estão no valor do modo.

        Compara com o valor gravado, não com o modo do registro: o diário registra o modo novo
        antes dos passos, e uma troca interrompida, repetida, ainda precisa regravá-las. Na troca de
        tema ou na repetição de uma execução interrompida (`reapply`), vale para todas as chaves do que
        foi aplicado: o tema é reaplicado.
        """
        steps: list[Step] = []
        for settings in SETTINGS_SETS.values():
            if getattr(state, settings.name) is None or not (settings.mode_keys or reapply):
                continue
            keys = None if reapply else settings.mode_keys
            for (file, group, key), value in self._settings_values(state, mode, settings, keys).items():
                if self.kde.read(file, group, key) == value:
                    continue
                steps.append(
                    Step(
                        f"{file} [{group}] {key} = {value} (modo {mode})",
                        partial(self.kde.write, file, group, key, value),
                    )
                )
        return steps

    def _theme_name(self, state: State) -> str:
        """Nome do tema instalado, para as mensagens: do build, se ele ainda tiver o tema."""
        if state.theme is None:
            return LEGACY_THEME_NAME
        try:
            known = {info.slug: info.name for info in build_themes(self.build_dir)}
        except InstallError:
            # Só para a mensagem: sem o build (o `uninstall` e o `status` não dependem dele), fica a pasta.
            return state.theme
        return known.get(state.theme, state.theme)

    def _theme_switch_steps(self, state: State, mode: str, desired: Mapping[str, bytes]) -> list[Step]:
        """Na troca de tema, fontes, cursores e papel de parede aplicados passam ao tema novo.

        As configurações (`<nome> apply`) vêm de `_mode_settings_steps`. Os registros de volta não mudam.
        Cursores e papel de parede só mudam onde a sessão ainda usa os do tema que sai: o que o usuário
        escolheu depois fica.
        """
        steps: list[Step] = []
        if state.fonts is not None and "fonts" in state.components:
            parser = self._build_settings(state, mode, FONT_SETTINGS)
            for group, key in FONT_KEYS:
                value = parser.get(group, key, fallback="")
                if not value or "\n" in value:
                    raise InstallError(f"{FONT_SETTINGS}: falta [{group}] {key}; rode `make build`. Nada foi alterado.")
                if self.kde.read("kdeglobals", group, key) != value:
                    write = partial(self.kde.write, "kdeglobals", group, key, value)
                    steps.append(Step(f"kdeglobals [{group}] {key} = {value}", write))
        # Cursores, papel de parede e as chaves abaixo mudam mesmo sem o `apply` do instalador: se a
        # sessão usa um pacote do tema que sai (escolhido nas Configurações do Sistema), ele vai sumir.
        cursors = _component("cursors")
        old, new = _packages(state.files, cursors), _packages(desired, cursors)
        current = self._cursor_theme()
        if len(new) == 1 and current in old - new:
            target = next(iter(new))
            self._require_tools((identity.CURSOR_TOOL,))
            steps.append(Step(f"aplicar os cursores {target} (atual: {current})", partial(self._switch_cursor, target)))
        for component_id, entry, applied_by in LOOSE_THEME_KEYS:
            if applied_by is not None and getattr(state, applied_by) is not None:
                continue  # o conjunto aplicado já regrava a chave (`_mode_settings_steps`)
            component = _component(component_id)
            old, new = _packages(state.files, component), _packages(desired, component)
            value = self.kde.read(*entry)
            replacement = self._loose_target(component_id, new, mode)
            if value in old - new and replacement is not None:
                file, group, key = entry
                write = partial(self.kde.write, *entry, replacement)
                steps.append(Step(f"{file} [{group}] {key} = {replacement} (atual: {value})", write))
        wallpaper = _component("wallpaper")
        old, new = _packages(state.files, wallpaper), _packages(desired, wallpaper)
        if len(new) == 1 and old - new:
            self._require_tools(("qdbus6",))
            name = next(iter(new))
            stale = frozenset(self._package_uri(package) for package in old - new)
            steps.append(
                Step(
                    f"papel de parede {name} nas áreas de trabalho e na tela de bloqueio que usam o do tema anterior",
                    partial(self._repoint_wallpaper, stale, self._package_uri(name)),
                )
            )
        return steps

    def _loose_target(self, component_id: str, new: set[str], mode: str) -> str | None:
        """O pacote do tema novo que substitui o que sai numa chave fora dos conjuntos aplicados."""
        if component_id == "global-theme":
            assert self._installing is not None
            return self._installing.names[mode].global_theme
        if component_id == "kvantum":
            chosen = [name for name in new if name.endswith(mode.title())]
            return chosen[0] if len(chosen) == 1 else None
        return next(iter(new)) if len(new) == 1 else None

    def _package_uri(self, package: str) -> str:
        """Endereço do pacote de papel de parede: o plugin de imagem escolhe nele a imagem do tamanho da tela."""
        return self._data(f"wallpapers/{package}/metadata.json").parent.as_uri()

    def _repoint_wallpaper(self, stale: frozenset[str], target: str) -> None:
        def ours(image: str | None) -> bool:
            return image is not None and image.rstrip("/") in stale

        current = identity.parse_read(self.kde.evaluate_script(identity.read_script()))
        moved = [
            identity.Wallpaper(w.desktop, w.plugin, target)
            for w in current
            if w.plugin == identity.WALLPAPER_PLUGIN and ours(w.image)
        ]
        if moved:
            self._set_wallpapers(moved)
        if ours(self.kde.read(*identity.LOCKSCREEN_KEY)):
            self.kde.write(*identity.LOCKSCREEN_KEY, target)

    def _say_changes(self, changes: Sequence[FileChange]) -> None:
        counts = {action: sum(c.action == action for c in changes) for action in (CREATE, UPDATE, UNCHANGED)}
        summary = ", ".join(
            f"{n} a {action}" if action != UNCHANGED else f"{n} idêntico(s)" for action, n in counts.items()
        )
        roots = sorted({location_of(c.path).root for c in changes}, key=("data", "home").index)
        where = " e ".join(self.roots.display(Location(root, ".")) for root in roots) or "~/.local/share"
        self._say(f"Arquivos em {where}: {summary}")
        for change in changes:
            if change.action not in counts:
                self._say(f"  - {self._show(change.path)}: {change.action}")

    def install(
        self,
        mode: str,
        components: Sequence[str] | None = None,
        *,
        replace_existing: bool = False,
        force: bool = False,
        apply: bool = True,
        dry_run: bool = False,
    ) -> int:
        if mode not in MODES:
            raise InstallError(f"modo desconhecido: {mode!r}")
        with self._lock(dry_run):
            state = load_state(self.roots)
            theme = self.theme or (state.theme if state else None) or DEFAULT_THEME
            artifacts = load_artifacts(self.build_dir, theme)
            self._installing = artifacts
            try:
                return self._install(state, artifacts, mode, components, replace_existing, force, apply, dry_run)
            finally:
                self._installing = None

    def _install(
        self,
        state: State | None,
        artifacts: Artifacts,
        mode: str,
        components: Sequence[str] | None,
        replace_existing: bool,
        force: bool,
        apply: bool,
        dry_run: bool,
    ) -> int:
        theme = artifacts.theme
        switching = state is not None and state.theme != theme.slug
        if switching and not apply:
            raise InstallError(
                "trocar de tema exige aplicar na sessão: sem isso, o Plasma ficaria apontando para os arquivos "
                "do tema que sai. Repita sem --no-apply. Nada foi alterado."
            )
        selected = self._select(components, state)
        desired = artifacts.desired(mode, selected)
        self._require_tools(REQUIRED_TOOLS if apply else ("kreadconfig6",))
        active = self.kde.active()
        if state is None:
            if _uses(active, names_in(p for files in artifacts.files.values() for p in files)):
                raise InstallError(ALREADY_ACTIVE)
            previous = Previous(active.color_scheme, active.desktop_theme, active.konsole_profile)
        else:
            previous = state.previous
        changes, blocked = self._file_changes(desired, state, replace_existing=replace_existing, force=force)
        if blocked:
            raise InstallError("instalação recusada; nada foi alterado:\n" + "\n".join(f"  - {b}" for b in blocked))
        replaced_paths = state.replaced if state else {}
        backups_needed = {bid for c in changes if c.action == REMOVE and (bid := replaced_paths.get(c.path))}
        originals = {bid: load_backup(self.roots, bid) for bid in backups_needed}
        written = {c.path for c in changes if c.writes}
        steps = self._activation(mode, selected, artifacts, active, written) if apply else []
        completed: dict[str, dict[str, str | None]] = {}
        # Uma execução interrompida pode ter parado no meio das etapas da sessão (Ctrl+C numa troca):
        # a repetição reaplica tudo, como a troca, para nada ficar apontando para arquivos que saem.
        reapply = switching or (state is not None and state.status == IN_PROGRESS)
        if apply and state is not None:
            steps += self._mode_settings_steps(state, mode, reapply)
            if reapply:
                steps += self._theme_switch_steps(state, mode, desired)
                # A troca grava todas as chaves dos conjuntos aplicados: as que o registro ainda não tem
                # entram nele antes, com o valor atual (lido agora, antes de qualquer gravação).
                completed = {
                    settings.name: self._completed_record(state, settings)
                    for settings in SETTINGS_SETS.values()
                    if getattr(state, settings.name) is not None
                }
        # --no-apply não grava na sessão; mas as chaves que apontam para o pacote do modo antigo
        # (removido na troca) precisam ser lembradas, ou o Plasma volta ao padrão sem aviso.
        stale = self._mode_settings_steps(state, mode) if not apply and state is not None else []
        to_backup = [location_of(c.path) for c in changes if c.backup]
        if state is None:
            to_backup += config_locations()

        pending = [c for c in changes if c.action != UNCHANGED]
        settled = state is not None and state.status == INSTALLED and state.mode == mode and not switching
        if settled and state is not None and state.components == selected and not pending and not steps:
            self._say(f"Nada a fazer: {theme.name} {mode.title()} já está instalado e atualizado.")
            return 0

        if switching and state is not None:
            verb = f"Trocar o tema {self._theme_name(state)} por {theme.name} {mode.title()}"
        else:
            verb = f"{'Atualizar' if state else 'Instalar'} {theme.name} {mode.title()}"
        self._say(f"{verb}: {', '.join(selected)}")
        self._say_changes(changes)
        if to_backup:
            first = " (inclui as configurações de aparência e layout)" if state is None else ""
            self._say(f"Backup de {len(to_backup)} arquivo(s){first} em {backups_dir(self.roots)}")
        if steps:
            self._say("Na sessão do Plasma:")
            for step in steps:
                self._say(f"  - {step.description}")
        elif not apply:
            self._say("Na sessão do Plasma: nada (--no-apply).")
        if (
            state is not None
            and state.wallpaper is not None
            and not switching
            and any(c.action != UNCHANGED and c.path.startswith("wallpapers/") for c in changes)
        ):
            # O Plasma guarda a imagem escolhida na pasta do pacote; o endereço não muda.
            self._say("O papel de parede atualizado aparece no próximo login.")
        if switching and state is not None and state.layout:
            self._say(
                "Layout: os painéis ficam como estão, e os widgets passam a usar as cores do tema novo "
                "(`layout apply` aplica o arranjo do tema novo)."
            )
        if switching:
            self._say("Os pontos de volta continuam os de antes do primeiro `install` e de cada `apply`.")
        grown = [name for name, record in completed.items() if state is not None and record != getattr(state, name)]
        if grown:
            self._say(f"Chaves novas desde o `apply` ficam registradas antes de gravadas: {', '.join(grown)}.")
        if stale:
            self._say(
                f"Atenção: estas chaves continuam no modo anterior e apontam para arquivos que saem; "
                f"repita `install --mode {mode}` sem --no-apply para acertá-las:"
            )
            for step in stale:
                self._say(f"  - {step.description}")
        if (code := self._gate(dry_run)) is not None:
            return code

        backups = list(state.backups) if state else []
        replaced = dict(replaced_paths)
        if to_backup:
            reason = "antes da instalação" if state is None else "antes de atualizar a instalação"
            made = create_backup(self.roots, to_backup, reason)
            backups.append(made.id)
            self._say(f"Backup criado: {made.id}")
            for change in changes:
                if change.preexisting:
                    replaced.setdefault(change.path, made.id)
        created = list(state.created_dirs) if state else []
        for change in changes:
            if change.writes:
                for parent in reversed(PurePosixPath(change.path).parents):
                    name = str(parent)
                    if name != "." and name not in created and not self._folder(name).exists():
                        created.append(name)
        owned = dict(state.files) if state else {}
        # Diário: se a execução parar no meio, a próxima reconhece o que já foi gravado.
        journal = State(
            status=IN_PROGRESS,
            mode=mode,
            components=selected,
            previous=previous,
            files={**owned, **{c.path: sha256(desired[c.path]) for c in changes if c.action in {CREATE, ADOPT}}},
            created_dirs=created,
            replaced=replaced,
            backups=backups,
            # Numa troca, o registro só passa ao tema novo depois que a sessão o usa: interrompida em
            # qualquer ponto (falha, Ctrl+C, disco cheio), a repetição ainda é uma troca e refaz os passos.
            theme=state.theme if switching and state is not None else theme.slug,
        )
        # Os registros dos outros comandos (layout, fontes, papel de parede, cursores, `<nome> apply`)
        # passam inteiros: perdê-los apagaria o ponto de retorno deles. Todos os campos que não
        # foram definidos acima são copiados, inclusive os que vierem depois; uma lista à mão já
        # esqueceu o papel de parede e os cursores.
        if state is not None:
            for field in dataclasses.fields(State):
                if field.name not in INSTALL_FIELDS:
                    setattr(journal, field.name, getattr(state, field.name))
            for name, record in completed.items():
                setattr(journal, name, record)
        save_state(self.roots, journal)
        for change in changes:
            if change.writes:
                assert change.data is not None
                atomic_write(self._data(change.path), change.data)
        # Os arquivos que saem (o tema anterior, numa troca) só são removidos depois que a sessão
        # passou a usar os novos; até lá continuam no registro, e uma falha não deixa o Plasma
        # apontando para arquivos que não existem.
        removals = [change for change in changes if change.action == REMOVE]
        journal.files = {
            **{c.path: owned[c.path] for c in removals},
            **{path: sha256(data) for path, data in desired.items()},
        }
        save_state(self.roots, journal)

        try:
            for step in steps:
                self._say(f"Aplicando: {step.description}")
                step.run()
        except InstallError as exc:
            if switching:
                # A troca ficou pela metade: o registro continua "em andamento", e a próxima execução,
                # para o tema novo ou de volta ao anterior, reaplica tudo (`reapply`).
                save_state(self.roots, journal)
                raise InstallError(
                    f"arquivos instalados, mas a aplicação na sessão falhou: {exc}\n"
                    f"Repita `install --theme {theme.slug} --mode {mode}` para concluir a troca, "
                    f"`install --mode {mode}` para voltar ao tema anterior ou `uninstall` para desfazer."
                ) from None
            journal.status = INSTALLED
            save_state(self.roots, journal)
            raise InstallError(
                f"arquivos instalados, mas a aplicação na sessão falhou: {exc}\n"
                "Repita `install` para tentar de novo ou use `uninstall` para desfazer."
            ) from None
        if reapply and steps and state is not None:
            # As chaves regravadas valem já: o KWin relê a decoração, o D-Bus os serviços, os apps as fontes.
            for settings in SETTINGS_SETS.values():
                if getattr(state, settings.name) is not None:
                    self._after_settings(settings)
            if state.fonts is not None:
                self._notify_fonts()
        for change in removals:
            self._remove_owned(change.path, replaced, originals)
        journal.files = {path: sha256(data) for path, data in desired.items()}
        journal.replaced = {p: b for p, b in replaced.items() if p in journal.files}
        journal.created_dirs = self._prune(created)
        journal.status = INSTALLED
        journal.theme = theme.slug
        save_state(self.roots, journal)
        self._say(f"Concluído: {theme.name} {mode.title()} instalado.")
        if "konsole" in selected:
            self._say("Konsole: o perfil vale para janelas novas.")
        return 0

    def _remove_owned(self, path: str, replaced: Mapping[str, str], originals: Mapping[str, Backup]) -> None:
        """Remove um arquivo instalado; se ele substituiu um original, devolve o original."""
        backup_id = replaced.get(path)
        if backup_id is None:
            self._data(path).unlink(missing_ok=True)
            return
        backup = originals[backup_id]
        entry = backup.entry(location_of(path))
        if entry is None or not entry.present:
            raise InstallError(f"backup {backup_id} não contém o original de {self._show(path)}")
        restore_entry(self.roots, backup, entry)

    def set_mode(self, mode: str, *, dry_run: bool = False) -> int:
        state = load_state(self.roots)
        if state is None:
            raise InstallError("nenhum tema do Matiz está instalado; use `install --mode`")
        if state.theme is None and self.theme is None:
            # Trocar só o modo não pode trocar de tema sem aviso: a troca é com `install`.
            raise InstallError(LEGACY_THEME)
        return self.install(mode, state.components, dry_run=dry_run)

    # --- layout ------------------------------------------------------------

    def _require_state(self) -> State:
        state = load_state(self.roots)
        if state is None:
            raise InstallError("nenhum tema do Matiz está instalado; use `install` primeiro")
        if state.status != INSTALLED:
            raise InstallError("a última operação foi interrompida; repita `install` antes de mexer no layout")
        return state

    def _installed_layout(self, state: State) -> str:
        """O script de layout instalado, conferido com o sha256 do registro."""
        if "global-theme" not in state.components:
            listed = " ".join(f"--component {c}" for c in [*state.components, "global-theme"])
            raise InstallError(
                "o layout faz parte do componente global-theme, que não está instalado; "
                f"use `install --mode {state.mode} {listed}`. Nada foi alterado."
            )
        path = self._theme_artifacts(state).names[state.mode].layout_script
        target = self._data(path)
        digest = state.files.get(path)
        if digest is None or not target.is_file() or sha256(target.read_bytes()) != digest:
            raise InstallError(f"{self._show(path)}: ausente ou editado; repita `install`. Nada foi alterado.")
        return target.read_text(encoding="utf-8")

    def _check_shell(self) -> None:
        self._require_tools(LAYOUT_TOOLS)
        if not self.kde.shell_running():
            raise InstallError(
                f"o plasmashell não está rodando como serviço do systemd ({SHELL_SERVICE}); sem isso os painéis "
                "não podem ser restaurados com segurança. Nada foi alterado."
            )

    def _layout_entries(self, backup: Backup) -> list[Entry]:
        entries = [backup.entry(location) for location in LAYOUT_FILES]
        missing = [str(loc.path) for loc, entry in zip(LAYOUT_FILES, entries, strict=True) if entry is None]
        if missing:
            raise InstallError(f"backup {backup.id} não contém {', '.join(missing)}; nada foi alterado")
        return [entry for entry in entries if entry is not None]

    def _restore_shell_files(self, backup: Backup, entries: Sequence[Entry]) -> None:
        """Restaura arquivos que o plasmashell mantém em memória: com ele parado, senão ele os sobrescreve."""
        running = self.kde.runner.which("systemctl") is not None and self.kde.shell_running()
        if running:
            self._say("Parando o Plasma (os painéis somem por alguns segundos)...")
            self.kde.stop_shell()
        try:
            for entry in entries:
                restore_entry(self.roots, backup, entry)
        finally:
            if running:
                self._say("Iniciando o Plasma...")
                try:
                    self.kde.start_shell()
                except InstallError as exc:
                    raise InstallError(f"{exc}\nInicie o Plasma com: systemctl --user start {SHELL_SERVICE}") from None

    def layout_apply(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            script = self._installed_layout(state)
            self._check_shell()
            first = state.layout is None
            self._say(f"Aplicar o layout {self._theme_name(state)} ({state.mode}):")
            self._say("  - troca todos os painéis pela barra superior e pelo dock")
            self._say("  - troca os widgets de relógio, player, monitores e clima da área de trabalho")
            self._say("  - mantém o wallpaper e os demais widgets")
            if first:
                self._say(f"Backup dos painéis em {backups_dir(self.roots)}; `layout revert` volta a eles.")
            else:
                self._say(f"Ponto de retorno: backup {state.layout} (`layout revert`).")
            if (code := self._gate(dry_run)) is not None:
                return code

            if first:
                made = create_backup(self.roots, list(LAYOUT_FILES), "antes de aplicar o layout")
                state.layout = made.id
                state.backups.append(made.id)
                save_state(self.roots, state)
                self._say(f"Backup criado: {made.id}")
            self._say("Aplicando o layout no Plasma...")
            # Duas chamadas: os widgets removidos só somem depois que o script termina, e os
            # novos desviariam deles (verificado no Plasma 6.8.4).
            cleared = False
            try:
                output = self.kde.evaluate_script(LAYOUT_CLEAR_ONLY + script)
                if LAYOUT_CLEARED in output:
                    cleared = True
                    output = self.kde.evaluate_script(script)
            except InstallError as exc:
                raise InstallError(
                    f"{exc}\nO layout pode ter sido aplicado em parte; `layout revert` volta ao backup {state.layout}."
                ) from None
            if LAYOUT_DONE in output:
                self._say("Concluído: layout aplicado. A tecla Meta abre o lançador da barra superior.")
                self._say("O Clima pede a cidade na primeira vez (botão Configurar no cartão).")
                return 0
            lines = output.splitlines()
            refused = [line.removeprefix(LAYOUT_FAILED) for line in lines if line.startswith(LAYOUT_FAILED)]
            if refused and not cleared:
                if first:
                    state.layout = None
                    save_state(self.roots, state)
                raise InstallError(f"o Plasma não aplicou o layout: {refused[0]}. Nada foi alterado.")
            raise InstallError(
                f"o script de layout não confirmou a conclusão (saída: {output.strip() or 'vazia'}); "
                f"`layout revert` volta ao backup {state.layout}."
            )

    # --- Fontes globais -----------------------------------------------------------

    def _font_settings(self, state: State) -> dict[tuple[str, str], str]:
        """Valores do build para as chaves de fonte; exige o componente fonts instalado e íntegro."""
        if "fonts" not in state.components:
            listed = " ".join(f"--component {c}" for c in [*state.components, "fonts"])
            raise InstallError(
                "as fontes Inter e JetBrains Mono fazem parte do componente fonts, que não está instalado; "
                f"use `install --mode {state.mode} {listed}`. Nada foi alterado."
            )
        broken = [
            path
            for path, digest in state.files.items()
            if path.startswith(f"{FONTS_DIR}/")
            and (not self._data(path).is_file() or sha256(self._data(path).read_bytes()) != digest)
        ]
        if broken:
            raise InstallError(f"{self._show(broken[0])}: ausente ou editado; repita `install`. Nada foi alterado.")
        parser = self._build_settings(state, state.mode, FONT_SETTINGS)
        values: dict[tuple[str, str], str] = {}
        for group, key in FONT_KEYS:
            value = parser.get(group, key, fallback="")
            if not value or "\n" in value:
                raise InstallError(f"{FONT_SETTINGS}: falta [{group}] {key}; rode `make build`. Nada foi alterado.")
            values[(group, key)] = value
        return values

    def _build_settings(self, state: State, mode: str, name: str) -> configparser.ConfigParser:
        """Lê um arquivo de configurações gerado (installer/*.kconfig) do build do tema, num modo."""
        data = self._theme_artifacts(state).files[mode].get(name)
        if data is None:
            raise InstallError(f"build sem {name}; rode `make build`. Nada foi alterado.")
        parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
        parser.optionxform = str  # type: ignore[assignment,method-assign]
        parser.read_string(data.decode("utf-8"))
        return parser

    def _notify_fonts(self) -> None:
        """Pede aos apps abertos e ao KWin que releiam as fontes; sem as ferramentas, valem ao reabrir."""
        if self.kde.runner.which("dbus-send"):
            self.kde.notify_font_change()
        if self.kde.runner.which("qdbus6"):
            self.kde.reconfigure_kwin()

    def fonts_apply(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            values = self._font_settings(state)
            first = state.fonts is None
            self._say("Usar as fontes do tema em todos os aplicativos (kdeglobals):")
            for (group, key), value in values.items():
                self._say(f"  - [{group}] {key} = {value.split(',', 2)[0]} {value.split(',', 2)[1]} pt")
            if first:
                self._say("Os valores atuais ficam registrados; `fonts revert` e `uninstall` voltam a eles.")
            if (code := self._gate(dry_run)) is not None:
                return code

            if first:
                state.fonts = {
                    f"{group}/{key}": (self.kde.read("kdeglobals", group, key) or None) for group, key in FONT_KEYS
                }
                save_state(self.roots, state)
            for (group, key), value in values.items():
                self.kde.write("kdeglobals", group, key, value)
            self._notify_fonts()
            self._say("Concluído: fontes aplicadas.")
            self._say(
                "Aplicativos abertos antes de as fontes serem instaladas só as enxergam ao reabrir; "
                "os painéis e as barras de título, ao sair e entrar na sessão."
            )
            return 0

    def _revert_fonts(self, previous: dict[str, str | None]) -> None:
        for name in previous:
            group, _, key = name.partition("/")
            if (group, key) not in FONT_KEYS:
                raise InstallError(f"registro: chave de fonte inesperada {name!r}; nada foi alterado")
        for name, value in previous.items():
            group, _, key = name.partition("/")
            if value is None:
                self.kde.delete("kdeglobals", group, key)
            else:
                self.kde.write("kdeglobals", group, key, value)
        self._notify_fonts()

    def fonts_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.fonts is None:
                raise InstallError("as fontes do tema não foram aplicadas por `fonts apply`; nada a desfazer")
            self._say("Voltar às fontes de antes do `fonts apply`:")
            for name, value in state.fonts.items():
                self._say(f"  - {name}: {value if value is not None else 'padrão do sistema (remover a chave)'}")
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_fonts(state.fonts)
            state.fonts = None
            save_state(self.roots, state)
            self._say("Concluído: fontes anteriores restauradas.")
            return 0

    # --- Papel de parede e cursores (etapa 7) ------------------------------------

    def _component_name(self, state: State, component: str, command: str) -> str:
        """Nome da pasta instalada de um componente (o pacote ou o tema), conferido com o registro."""
        if component not in state.components:
            listed = " ".join(f"--component {c}" for c in [*state.components, component])
            raise InstallError(
                f"`{command}` precisa do componente {component}, que não está instalado; "
                f"use `install --mode {state.mode} {listed}`. Nada foi alterado."
            )
        paths = [path for path in state.files if (owner := component_of(path)) and owner.id == component]
        broken = [
            path
            for path in paths
            if not self._data(path).is_file() or sha256(self._data(path).read_bytes()) != state.files[path]
        ]
        if broken:
            raise InstallError(f"{self._show(broken[0])}: ausente ou editado; repita `install`. Nada foi alterado.")
        owner = next(c for c in COMPONENTS if c.id == component)
        names = {package_of(path, owner) for path in paths}
        if len(names) != 1:
            raise InstallError(f"componente {component}: esperado um só pacote, há {sorted(names)}. Nada foi alterado.")
        return names.pop()

    def _set_wallpapers(self, wallpapers: list[identity.Wallpaper]) -> None:
        output = self.kde.evaluate_script(identity.set_script(wallpapers))
        if identity.WALLPAPER_DONE not in output:
            raise InstallError(
                f"o Plasma não confirmou a troca do papel de parede (saída: {output.strip() or 'vazia'})"
            )

    def wallpaper_apply(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            package = self._component_name(state, "wallpaper", "wallpaper apply")
            self._require_tools(("qdbus6", "kreadconfig6", "kwriteconfig6"))
            image = self._package_uri(package)
            first = state.wallpaper is None
            self._say(f"Usar o papel de parede {package}:")
            self._say("  - em todas as áreas de trabalho (plugin de imagem do Plasma)")
            self._say(f"  - na tela de bloqueio ({identity.LOCKSCREEN_KEY[0]})")
            if first:
                self._say("O papel de parede atual fica registrado; `wallpaper revert` e `uninstall` voltam a ele.")
            if (code := self._gate(dry_run)) is not None:
                return code

            current = identity.parse_read(self.kde.evaluate_script(identity.read_script()))
            record = dict(state.wallpaper or {})
            # Áreas de trabalho novas desde o último apply também ganham o ponto de retorno.
            for name, value in identity.record_entries(current).items():
                record.setdefault(name, value)
            if identity.LOCKSCREEN_ENTRY not in record:
                record[identity.LOCKSCREEN_ENTRY] = self.kde.read(*identity.LOCKSCREEN_KEY) or None
            state.wallpaper = record
            save_state(self.roots, state)
            ours = [identity.Wallpaper(w.desktop, identity.WALLPAPER_PLUGIN, image) for w in current]
            self._set_wallpapers(ours)
            self.kde.write(*identity.LOCKSCREEN_KEY, image)
            self._say("Concluído: papel de parede aplicado.")
            return 0

    def _reachable_wallpaper(self, saved: identity.WallpaperRecord) -> tuple[identity.WallpaperRecord, list[str]]:
        """O registro com o que sumiu da máquina trocado pelo padrão: plugin de imagem e a imagem padrão."""
        notes: list[str] = []
        desktops = []
        for w in saved.desktops:
            if not self.available.wallpaper_plugin(w.plugin):
                notes.append(
                    f"área de trabalho {w.desktop}: o plugin {w.plugin} não existe mais; volta à imagem padrão"
                )
                w = identity.Wallpaper(w.desktop, identity.WALLPAPER_PLUGIN, "")
            elif w.plugin == identity.WALLPAPER_PLUGIN and w.image and not self.available.image(w.image):
                notes.append(f"área de trabalho {w.desktop}: {w.image} não existe mais; volta à imagem padrão")
                w = identity.Wallpaper(w.desktop, w.plugin, "")
            desktops.append(w)
        lockscreen = saved.lockscreen
        if lockscreen is not None and not self.available.image(lockscreen):
            notes.append(f"tela de bloqueio: {lockscreen} não existe mais; volta à imagem padrão")
            lockscreen = None
        return identity.WallpaperRecord(desktops, lockscreen), notes

    def _revert_wallpaper(self, saved: identity.WallpaperRecord) -> None:
        self._set_wallpapers(saved.desktops)
        if saved.lockscreen is None:
            self.kde.delete(*identity.LOCKSCREEN_KEY)
        else:
            self.kde.write(*identity.LOCKSCREEN_KEY, saved.lockscreen)

    def _say_wallpaper_record(self, saved: identity.WallpaperRecord, notes: Sequence[str] = ()) -> None:
        for note in notes:
            self._say(f"  - aviso: {note}")
        for w in saved.desktops:
            image = w.image or "a padrão do Plasma"
            self._say(f"  - área de trabalho {w.desktop}: plugin {w.plugin}, imagem {image}")
        self._say(f"  - tela de bloqueio: {saved.lockscreen or 'a padrão do Plasma (remover a chave)'}")

    def wallpaper_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.wallpaper is None:
                raise InstallError("`wallpaper apply` não foi usado; nada a desfazer")
            saved, notes = self._reachable_wallpaper(identity.parse_record(state.wallpaper))
            self._require_tools(("qdbus6", "kwriteconfig6"))
            self._say("Voltar ao papel de parede de antes do `wallpaper apply`:")
            self._say_wallpaper_record(saved, notes)
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_wallpaper(saved)
            state.wallpaper = None
            save_state(self.roots, state)
            self._say("Concluído: papel de parede anterior restaurado.")
            return 0

    def _cursor_theme(self) -> str | None:
        return self.kde.read(*identity.CURSOR_KEY) or None

    def _switch_cursor(self, target: str) -> None:
        """Aplica `target` se ainda não for o tema da sessão (a ferramenta ignora o tema já aplicado)."""
        if (self._cursor_theme() or identity.CURSOR_DEFAULT) != target:
            self.kde.apply_cursor_theme(target)

    def cursors_apply(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            theme = self._component_name(state, "cursors", "cursors apply")
            self._require_tools((identity.CURSOR_TOOL, "kreadconfig6"))
            current = self._cursor_theme()
            first = state.cursors is None
            self._say(f"Usar os cursores {theme} (atual: {current or f'{identity.CURSOR_DEFAULT}, o padrão'}).")
            if first:
                self._say("O tema atual fica registrado; `cursors revert` e `uninstall` voltam a ele.")
            if (code := self._gate(dry_run)) is not None:
                return code
            if first:
                state.cursors = {identity.CURSOR_ENTRY: current}
                save_state(self.roots, state)
            try:
                self._switch_cursor(theme)
            except InstallError:
                if first:
                    # A ferramenta confere o tema antes de trocar: se falhou, nada mudou e o registro não vale.
                    state.cursors = None
                    save_state(self.roots, state)
                raise
            self._say("Concluído: cursores aplicados.")
            self._say("Aplicativos X11 e GTK 3 abertos antes trocam o cursor ao reabrir.")
            return 0

    def _cursor_record(self, record: Mapping[str, str | None]) -> str | None:
        if set(record) != {identity.CURSOR_ENTRY}:
            raise InstallError(f"registro: chaves inesperadas em `cursors`: {sorted(record)}; nada foi alterado")
        return record[identity.CURSOR_ENTRY]

    def _cursor_target(self, previous: str | None) -> tuple[str | None, str]:
        """O tema a que o revert volta e um aviso; um tema que sumiu da máquina vira o padrão."""
        if previous is None or self.available.cursor_theme(previous):
            return previous, ""
        return None, f"{previous} não existe mais nesta máquina; volta ao padrão do Plasma"

    def _revert_cursors(self, previous: str | None) -> None:
        target, _ = self._cursor_target(previous)
        if target is not None or self.available.cursor_theme(identity.CURSOR_DEFAULT):
            self._switch_cursor(target or identity.CURSOR_DEFAULT)
        if target is None:
            # Sem a chave, como antes; o padrão do Plasma é o mesmo tema que acabou de ser aplicado.
            self.kde.delete(*identity.CURSOR_KEY)

    def cursors_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.cursors is None:
                raise InstallError("`cursors apply` não foi usado; nada a desfazer")
            previous = self._cursor_record(state.cursors)
            self._require_tools((identity.CURSOR_TOOL, "kreadconfig6", "kwriteconfig6"))
            target, gone = self._cursor_target(previous)
            self._say(f"Voltar aos cursores {target or f'{identity.CURSOR_DEFAULT} (padrão, remover a chave)'}.")
            if gone:
                self._say(f"  - aviso: {gone}")
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_cursors(previous)
            state.cursors = None
            save_state(self.roots, state)
            self._say("Concluído: cursores anteriores restaurados.")
            return 0

    # --- Conjuntos de configurações: decoração das janelas e Dolphin ----------------

    def _settings_values(
        self, state: State, mode: str, settings: SettingsSet, keys: Sequence[tuple[str, str, str]] | None = None
    ) -> dict[tuple[str, str, str], str]:
        parser = self._build_settings(state, mode, settings.build_file)
        values: dict[tuple[str, str, str], str] = {}
        for file, group, key in settings.keys if keys is None else keys:
            value = parser.get(f"{file}:{group}", key, fallback="")
            if not value or "\n" in value:
                raise InstallError(
                    f"{settings.build_file}: falta [{file}:{group}] {key}; rode `make build`. Nada foi alterado."
                )
            values[(file, group, key)] = value
        return values

    def _after_settings(self, settings: SettingsSet) -> None:
        """O KWin relê a decoração (sem o qdbus6, as janelas mudam ao entrar de novo na sessão) e o
        barramento relê os serviços D-Bus."""
        if settings.reconfigure_kwin and self.kde.runner.which("qdbus6"):
            self.kde.reconfigure_kwin()
        if settings.dbus_service:
            if self.kde.runner.which("dbus-send"):
                self.kde.reload_dbus()
            else:
                self._say("Sem o dbus-send, a troca do serviço D-Bus vale a partir da próxima sessão.")

    def _check_settings(self, state: State, settings: SettingsSet) -> None:
        missing = [c for c in settings.components if c not in state.components]
        if missing:
            listed = " ".join(f"--component {c}" for c in [*state.components, *missing])
            raise InstallError(
                f"`{settings.name} apply` precisa dos componentes {', '.join(missing)}, que não estão instalados; "
                f"use `install --mode {state.mode} {listed}`. Nada foi alterado."
            )
        if settings.required_file:
            # Um registro de antes do arquivo existir (atualizou o repositório sem repetir `install`)
            # aplicaria a configuração sem o arquivo, e o Plasma usaria o padrão.
            value = (
                self._settings_values(state, state.mode, settings)[settings.required_key]
                if settings.required_key
                else ""
            )
            path = settings.required_file.format(value=value)
            digest = state.files.get(path)
            if digest is None or not self._data(path).is_file() or sha256(self._data(path).read_bytes()) != digest:
                listed = " ".join(f"--component {c}" for c in state.components)
                raise InstallError(
                    f"`{settings.name} apply`: {self._show(path)} não está instalado ou foi editado; "
                    f"repita `install --mode {state.mode} {listed}`. Nada foi alterado."
                )
        absent = self.kde.missing_tools(settings.tools)
        if absent:
            raise InstallError(
                f"`{settings.name} apply` precisa de {', '.join(absent)} ({settings.tools_source}), "
                f"que não foi encontrado; {settings.tools_fix}. Nada foi alterado."
            )
        if settings.desktop_file and self._desktop_file(settings.desktop_file) is None:
            raise InstallError(
                f"`{settings.name} apply`: {settings.desktop_file} não está em nenhuma pasta applications; "
                f"{settings.tools_fix}. Nada foi alterado."
            )
        if (
            "kvantum" in settings.components
            and self.roots.data.resolve() != (self.roots.home / ".local/share").resolve()
        ):
            # O Kvantum 1.1.9 procura temas em ~/.local/share/themes fixo, sem ler $XDG_DATA_HOME.
            raise InstallError(
                f"o Kvantum só procura temas em {self.roots.home / '.local/share/themes'}, e $XDG_DATA_HOME aponta "
                f"para {self.roots.data}; o tema instalado não seria encontrado. Nada foi alterado."
            )
        if settings.dbus_service:
            target = self._data(settings.dbus_service)
            if target.exists() and not _our_service(target):
                raise InstallError(f"{target}: existe e não foi criado por este instalador. Nada foi alterado.")

    def _vitral_health(self) -> list[tuple[str, str]]:
        """Com o Vitral aplicado, o programa, o .desktop e o serviço D-Bus ainda existem?

        Sem eles, as pastas, o "mostrar na pasta" e o Meta+E apontam para nada.
        """
        fix = "reinstale com `make vitral-install` ou volte ao anterior com `vitral revert`"
        problems: list[str] = []
        if self.kde.runner.which(VITRAL.tools[0]) is None:
            problems.append("o programa vitral não está no PATH")
        if self._desktop_file(VITRAL.desktop_file) is None:
            problems.append(f"{VITRAL.desktop_file} não está em nenhuma pasta applications")
        service = self._data(VITRAL.dbus_service)
        if service.is_file() and _our_service(service):
            for line in service.read_text(encoding="utf-8").splitlines():
                program = line.removeprefix("Exec=").split(" ")[0] if line.startswith("Exec=") else ""
                if program and not Path(program).is_file():
                    problems.append(f"o serviço D-Bus inicia {program}, que não existe")
        if not problems:
            return [("ok", "Vitral aplicado: programa, .desktop e serviço D-Bus presentes")]
        return [("aviso", f"Vitral aplicado, mas {problem}; {fix}") for problem in problems]

    def _desktop_file(self, name: str) -> Path | None:
        """O .desktop nas pastas applications do XDG, na ordem de precedência; None se não houver."""
        dirs = [
            self.roots.data,
            *(Path(d) for d in self.env.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if d),
        ]
        return next((d / "applications" / name for d in dirs if (d / "applications" / name).is_file()), None)

    def _service_text(self, settings: SettingsSet) -> str:
        """Serviço D-Bus que inicia o programa (o primeiro de `tools`) em modo --daemon."""
        program = self.kde.runner.which(settings.tools[0])
        if program is None or not SAFE_EXEC.fullmatch(program):
            raise InstallError(
                f"caminho de {settings.tools[0]} inaceitável num serviço D-Bus: {program!r}. Nada foi alterado."
            )
        return f"{SERVICE_HEADER}[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec={program} --daemon\n"

    def _write_service(self, state: State, settings: SettingsSet) -> None:
        target = self._data(settings.dbus_service)
        parts = PurePosixPath(settings.dbus_service).parents
        for parent in reversed([p.as_posix() for p in parts if p.as_posix() != "."]):
            directory = self.roots.data / parent
            if not directory.exists():
                directory.mkdir()
                state.created_dirs = sorted({*state.created_dirs, parent})
        save_state(self.roots, state)
        atomic_write(target, self._service_text(settings).encode("utf-8"))

    def _remove_service(self, settings: SettingsSet) -> None:
        """Remove o serviço criado por `apply` (só se ainda for o do instalador)."""
        target = self._data(settings.dbus_service)
        if target.exists():
            if not _our_service(target):
                raise InstallError(f"{target}: foi trocado por outro arquivo; remova-o à mão se quiser")
            target.unlink()

    def _move_shortcut(self, state: State, settings: SettingsSet) -> None:
        """Passa Meta+E de `shortcut_from` para `shortcut_to`, guardando antes os atalhos dos dois."""
        if not settings.shortcut_to:
            return
        if self.kde.runner.which(SHORTCUT_TOOL) is None:
            self._say(f"Sem o {SHORTCUT_TOOL}, o atalho Meta+E ficou como estava.")
            return
        record: dict[str, str | None] = getattr(state, settings.name)
        desktops = (settings.shortcut_to, settings.shortcut_from)
        for entry, desktop in zip(settings.shortcut_entries, desktops, strict=True):
            # Registros anteriores ao atalho (2026-12-16) ganham o ponto de retorno na primeira vez.
            if entry not in record:
                record[entry] = json.dumps([list(seq) for seq in self.kde.launch_shortcut(desktop)])
        save_state(self.roots, state)
        current = self.kde.launch_shortcut(settings.shortcut_from)
        taken_from_source = META_E in current
        if taken_from_source:
            self.kde.set_launch_shortcut(settings.shortcut_from, "", [seq for seq in current if seq != META_E])
        self.kde.set_launch_shortcut(settings.shortcut_to, settings.shortcut_name, [META_E])
        if META_E not in self.kde.launch_shortcut(settings.shortcut_to):
            if taken_from_source:
                # Ninguém fica sem a tecla: ela volta para onde estava.
                self.kde.set_launch_shortcut(settings.shortcut_from, "", current)
            raise InstallError(
                f"o kglobalaccel não aceitou Meta+E para {settings.shortcut_to}: a tecla deve estar em uso por outro "
                f"atalho. O atalho continua como estava; o resto do `{settings.name} apply` foi feito. Libere a "
                "tecla em Configurações do Sistema > Atalhos e rode o apply de novo, ou desfaça com "
                f"`{settings.name} revert`."
            )

    def _restore_shortcuts(self, settings: SettingsSet, stored: Mapping[str, list[KeySequence]]) -> None:
        """Devolve os atalhos guardados, o destino primeiro: assim Meta+E fica livre para a origem."""
        if not settings.shortcut_to:
            return
        desktops = (settings.shortcut_to, settings.shortcut_from)
        for entry, desktop in zip(settings.shortcut_entries, desktops, strict=True):
            if entry in stored:
                self.kde.set_launch_shortcut(desktop, "", stored[entry])

    def settings_apply(self, name: str, *, dry_run: bool = False) -> int:
        settings = SETTINGS_SETS[name]
        with self._lock(dry_run):
            state = self._require_state()
            self._check_settings(state, settings)
            values = self._settings_values(state, state.mode, settings)
            first = getattr(state, name) is None
            record = self._completed_record(state, settings)
            self._say(settings.applying)
            for (file, group, key), value in values.items():
                self._say(f"  - {file} [{group}] {key} = {value}")
            if settings.dbus_service:
                self._say(
                    f"  - criar {self._show(settings.dbus_service)}: o D-Bus inicia o {settings.tools[0]} "
                    'para os pedidos de "mostrar na pasta" (org.freedesktop.FileManager1)'
                )
            if settings.shortcut_to:
                self._say(
                    f"  - atalho global Meta+E: inicia {settings.shortcut_to} em vez de {settings.shortcut_from} "
                    "(pelo kglobalaccel, como nas Configurações do Sistema)"
                )
            if first:
                self._say(f"Os valores atuais ficam registrados; `{name} revert` e `uninstall` voltam a eles.")
            elif record != getattr(state, name):
                self._say(f"As chaves novas desde o primeiro `{name} apply` também ficam registradas.")
            if (code := self._gate(dry_run)) is not None:
                return code

            if record != getattr(state, name):
                setattr(state, name, record)
                save_state(self.roots, state)
            for (file, group, key), value in values.items():
                self.kde.write(file, group, key, value)
            if settings.dbus_service:
                self._write_service(state, settings)
            self._after_settings(settings)
            self._move_shortcut(state, settings)
            self._say(settings.applied)
            return 0

    def _completed_record(self, state: State, settings: SettingsSet) -> dict[str, str | None]:
        """O registro do conjunto com os valores atuais das chaves que ele ainda não tem.

        Uma chave que entrou no tema depois do primeiro `apply` (o Dolphin ganhou `IconSize`, por
        exemplo) seria gravada sem ponto de volta; registrada antes, `revert` e `uninstall` a desfazem.
        """
        record = dict(getattr(state, settings.name) or {})
        for file, group, key in settings.keys:
            record.setdefault(f"{file}/{group}/{key}", self.kde.read(file, group, key) or None)
        return record

    def _revert_plan(self, settings: SettingsSet, previous: Mapping[str, str | None]) -> RevertPlan:
        """Valida o registro de um conjunto antes de qualquer mudança (revert e uninstall)."""
        known = {"/".join(entry) for entry in settings.keys}
        unknown = [name for name in previous if name not in known and name not in settings.shortcut_entries]
        if unknown:
            raise InstallError(f"registro: chave inesperada em `{settings.name}`: {unknown[0]!r}; nada foi alterado")
        shortcuts = {name: _stored_keys(previous[name]) for name in previous if name in settings.shortcut_entries}
        if shortcuts and self.kde.runner.which(SHORTCUT_TOOL) is None:
            raise InstallError(f"o {SHORTCUT_TOOL} é preciso para devolver o atalho Meta+E; nada foi alterado")
        foreign = False
        if settings.dbus_service:
            target = self._data(settings.dbus_service)
            foreign = target.exists() and not _our_service(target)
        values = {name: value for name, value in previous.items() if name not in settings.shortcut_entries}
        missing = []
        for entry, kind in settings.availability:
            name = "/".join(entry)
            value = values.get(name)
            if value is not None and not self.available.check(kind, value):
                values[name] = None
                missing.append(f"{value} não existe mais nesta máquina; {name} volta ao padrão do Plasma")
        return RevertPlan(shortcuts, foreign, values, missing)

    def _say_revert_plan(self, settings: SettingsSet, plan: RevertPlan) -> None:
        for note in plan.missing:
            self._say(f"  - aviso: {note}")
        if not settings.dbus_service:
            return
        if plan.foreign_service:
            self._say(
                f"  - {self._show(settings.dbus_service)}: foi trocado por outro arquivo depois do apply; "
                "fica como está (remova-o à mão se não for seu)"
            )
        else:
            self._say(f"  - remover {self._show(settings.dbus_service)}")

    def _revert_settings(self, settings: SettingsSet, previous: dict[str, str | None], plan: RevertPlan) -> None:
        known = {"/".join(entry): entry for entry in settings.keys}
        for name, value in plan.values.items():
            file, group, key = known[name]
            if value is None:
                self.kde.delete(file, group, key)
            else:
                self.kde.write(file, group, key, value)
        if settings.dbus_service and not plan.foreign_service:
            self._remove_service(settings)
        self._restore_shortcuts(settings, plan.shortcuts)
        self._after_settings(settings)

    def settings_revert(self, name: str, *, dry_run: bool = False) -> int:
        settings = SETTINGS_SETS[name]
        with self._lock(dry_run):
            state = self._require_state()
            previous: dict[str, str | None] | None = getattr(state, name)
            if previous is None:
                raise InstallError(f"`{name} apply` não foi usado; nada a desfazer")
            self._say(f"Voltar ao que havia antes do `{name} apply`:")
            plan = self._revert_plan(settings, previous)
            for key, value in previous.items():
                if key in settings.shortcut_entries:
                    self._say(f"  - {key}: {_describe_keys(value)}")
                else:
                    value = plan.values[key]
                    self._say(f"  - {key}: {value if value is not None else 'padrão do sistema (remover a chave)'}")
            self._say_revert_plan(settings, plan)
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_settings(settings, previous, plan)
            setattr(state, name, None)
            if settings.dbus_service:
                # Só as pastas do serviço que o instalador criou, e só se ficaram vazias.
                ours = [d for d in state.created_dirs if settings.dbus_service.startswith(d + "/")]
                state.created_dirs = sorted({*(d for d in state.created_dirs if d not in ours), *self._prune(ours)})
            save_state(self.roots, state)
            self._say(settings.reverted)
            return 0

    def layout_dock(self, position: str, *, dry_run: bool = False) -> int:
        script = dock_script(position)
        with self._lock(dry_run):
            state = self._require_state()
            if state.layout is None:
                raise InstallError("o layout do Matiz não foi aplicado; use `layout apply` primeiro")
            self._require_tools(("qdbus6",))
            self._say(f"Mover o dock para {DOCK_POSITIONS[position]}.")
            if (code := self._gate(dry_run)) is not None:
                return code
            output = self.kde.evaluate_script(script)
            moved = output.strip().removeprefix("graphite-blue: dock ")
            if not moved.isdigit() or moved == "0":
                raise InstallError("dock não encontrado (nenhum painel com a lista de tarefas); nada foi alterado")
            self._say(f"Concluído: dock {DOCK_POSITIONS[position]}.")
            self._say("`layout apply` volta à posição definida nos tokens (layout.dock.position).")
            return 0

    def layout_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.layout is None:
                raise InstallError("o layout não foi aplicado por este instalador; nada a desfazer")
            backup = load_backup(self.roots, state.layout)
            entries = self._layout_entries(backup)
            self._require_tools(("systemctl",))
            self._say(f"Voltar os painéis e widgets ao backup {backup.id} ({backup.created}):")
            self._say("  - parar o Plasma, restaurar a configuração dos painéis e iniciá-lo de novo")
            self._say("O layout atual vai antes para um novo backup.")
            if (code := self._gate(dry_run)) is not None:
                return code
            before = create_backup(self.roots, list(LAYOUT_FILES), f"antes de desfazer o layout ({backup.id})")
            self._say(f"Backup do layout atual: {before.id}")
            self._restore_shell_files(backup, entries)
            state.layout = None
            state.backups.append(before.id)
            save_state(self.roots, state)
            self._say(f"Concluído: painéis restaurados. Para voltar ao layout desfeito: restore {before.id}")
            return 0

    # --- uninstall ---------------------------------------------------------

    def _revert_steps(self, previous: Previous, active: ActiveNames, ours: NameSets, force: bool) -> list[Step]:
        steps: list[Step] = []
        if active.color_scheme in ours.color_schemes:
            target = previous.color_scheme
            gone = ""
            if target is not None and target not in ours.color_schemes and not self.available.color_scheme(target):
                # Sumiu da máquina: o de fábrica do Plasma, se existir; senão, como sem anterior.
                gone = f" ({target} não existe mais nesta máquina)"
                target = DEFAULT_COLOR_SCHEME if self.available.color_scheme(DEFAULT_COLOR_SCHEME) else None
            if target is None or target in ours.color_schemes:
                if not force:
                    raise InstallError(
                        "não há esquema de cores anterior registrado. Escolha outro em Configurações do Sistema, "
                        "use `restore`, ou repita com --force para remover sem trocar o esquema. Nada foi alterado."
                    )
            else:
                steps.append(
                    Step(f"aplicar esquema de cores {target}{gone}", partial(self.kde.apply_color_scheme, target))
                )
        if active.desktop_theme in ours.desktop_themes:
            theme = previous.desktop_theme
            gone = ""
            if theme not in ours.desktop_themes and not self.available.desktop_theme(theme):
                gone = f" ({theme} não existe mais nesta máquina)"
            theme = DEFAULT_DESKTOP_THEME if theme in ours.desktop_themes or gone else theme
            if self.available.desktop_theme(theme):
                steps.append(
                    Step(f"aplicar tema do Plasma {theme}{gone}", partial(self.kde.apply_desktop_theme, theme))
                )
            else:
                # Nem o padrão existe: o Plasma usa o próprio, embutido, quando o tema some.
                steps.append(
                    Step(f"tema do Plasma: nenhum disponível para aplicar{gone}; o Plasma usa o embutido", _nothing)
                )
        if active.konsole_profile in ours.konsole_profiles:
            profile = previous.konsole_profile
            if profile and not self.available.konsole_profile(profile):
                steps.append(
                    Step(
                        f"voltar o Konsole ao perfil padrão de fábrica ({profile} não existe mais nesta máquina)",
                        partial(self.kde.delete, "konsolerc", "Desktop Entry", "DefaultProfile"),
                    )
                )
            elif profile:
                steps.append(
                    Step(
                        f"voltar o perfil padrão do Konsole para {profile}",
                        partial(self.kde.write, "konsolerc", "Desktop Entry", "DefaultProfile", profile),
                    )
                )
            else:
                steps.append(
                    Step(
                        "voltar o Konsole ao perfil padrão de fábrica",
                        partial(self.kde.delete, "konsolerc", "Desktop Entry", "DefaultProfile"),
                    )
                )
        return steps

    def uninstall(self, *, force: bool = False, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = load_state(self.roots)
            if state is None:
                raise InstallError("nenhum tema do Matiz está instalado; nada a remover")
            self._require_tools()
            layout_backup = load_backup(self.roots, state.layout) if state.layout else None
            layout_entries = self._layout_entries(layout_backup) if layout_backup else []
            if layout_backup:
                self._require_tools(("systemctl",))
            steps = self._revert_steps(state.previous, self.kde.active(), names_in(state.files), force)
            originals = {bid: load_backup(self.roots, bid) for bid in set(state.replaced.values())}
            plans = {
                settings.name: self._revert_plan(settings, previous)
                for settings in SETTINGS_SETS.values()
                if (previous := getattr(state, settings.name)) is not None
            }
            wallpaper, wallpaper_notes = (
                self._reachable_wallpaper(identity.parse_record(state.wallpaper))
                if state.wallpaper is not None
                else (None, [])
            )
            if wallpaper is not None:
                self._require_tools(("qdbus6",))
            cursor = self._cursor_record(state.cursors) if state.cursors is not None else None
            if state.cursors is not None:
                self._require_tools((identity.CURSOR_TOOL,))
            remove: list[str] = []
            keep: list[str] = []
            for path, digest in sorted(state.files.items()):
                target = self._data(path)
                if not target.exists():
                    if path in state.replaced:
                        remove.append(path)
                elif sha256(target.read_bytes()) == digest:
                    remove.append(path)
                else:
                    keep.append(path)

            self._say(f"Remover {self._theme_name(state)} ({state.mode}): {', '.join(state.components)}")
            if layout_backup:
                self._say(f"Painéis: voltar ao backup {layout_backup.id} (o Plasma é reiniciado)")
            if state.fonts is not None:
                self._say("Fontes: voltar às de antes do `fonts apply`")
            if wallpaper is not None:
                self._say("Papel de parede: voltar ao de antes do `wallpaper apply`")
                self._say_wallpaper_record(wallpaper, wallpaper_notes)
            if state.cursors is not None:
                cursor_to, gone = self._cursor_target(cursor)
                self._say(f"Cursores: voltar a {cursor_to or identity.CURSOR_DEFAULT}")
                if gone:
                    self._say(f"  - aviso: {gone}")
            for settings in SETTINGS_SETS.values():
                if settings.name in plans:
                    self._say(f"{settings.label}: voltar ao que havia antes do `{settings.name} apply`")
                    self._say_revert_plan(settings, plans[settings.name])
            if steps:
                self._say("Na sessão do Plasma:")
                for step in steps:
                    self._say(f"  - {step.description}")
            restored = sum(path in state.replaced for path in remove)
            self._say(f"Arquivos: {len(remove) - restored} a remover, {restored} original(is) a devolver")
            for path in keep:
                self._say(f"  - {self._show(path)}: editado depois da instalação; será mantido")
            self._say("Os backups são mantidos.")
            if (code := self._gate(dry_run)) is not None:
                return code

            done: list[str] = []
            try:
                if layout_backup:
                    before = create_backup(self.roots, list(LAYOUT_FILES), "antes de remover o layout")
                    self._say(f"Backup do layout atual: {before.id}")
                    self._restore_shell_files(layout_backup, layout_entries)
                    state.layout = None
                    save_state(self.roots, state)
                    done.append("painéis")
                if state.fonts is not None:
                    self._revert_fonts(state.fonts)
                    state.fonts = None
                    save_state(self.roots, state)
                    done.append("fontes")
                if wallpaper is not None:
                    self._revert_wallpaper(wallpaper)
                    state.wallpaper = None
                    save_state(self.roots, state)
                    done.append("papel de parede")
                if state.cursors is not None:
                    self._revert_cursors(cursor)
                    state.cursors = None
                    save_state(self.roots, state)
                    done.append("cursores")
                for settings in SETTINGS_SETS.values():
                    previous = getattr(state, settings.name)
                    if previous is not None:
                        self._revert_settings(settings, previous, plans[settings.name])
                        setattr(state, settings.name, None)
                        save_state(self.roots, state)
                        done.append(settings.label.lower())
            except InstallError as exc:
                undone = ", ".join(done) or "nada"
                raise InstallError(
                    f"{exc}\nJá desfeito e registrado: {undone}. Nenhum arquivo do tema foi removido; "
                    "resolva o problema e rode `uninstall` de novo para concluir."
                ) from None
            for step in steps:
                self._say(f"Aplicando: {step.description}")
                try:
                    step.run()
                except InstallError as exc:
                    raise InstallError(f"{exc}\nNenhum arquivo foi removido.") from None
            for path in remove:
                self._remove_owned(path, state.replaced, originals)
            self._prune(state.created_dirs)
            remove_state(self.roots)
            self._say(f"Concluído: tema removido. Backups em {backups_dir(self.roots)}.")
            return 0

    # --- backup / restore --------------------------------------------------

    def backup(self) -> int:
        with locked(self.roots):
            made = create_backup(self.roots, config_locations(), "backup manual")
        present = sum(entry.present for entry in made.entries)
        self._say(f"Backup criado: {made.id} ({present} de {len(CONFIG_FILES)} arquivos existem) em {made.directory}")
        return 0

    def show_backups(self) -> int:
        items = list_backups(self.roots)
        if not items:
            self._say(f"Nenhum backup em {backups_dir(self.roots)}.")
        for backup_id, item in items:
            if isinstance(item, Backup):
                present = sum(entry.present for entry in item.entries)
                self._say(f"{backup_id}  {item.created}  {item.reason}  ({present} arquivo(s))")
            else:
                self._say(f"{backup_id}  INVÁLIDO: {item}")
        return 0

    def _restore_steps(self, backup: Backup, pending: Sequence[Entry]) -> list[Step]:
        active = self.kde.active()
        steps: list[Step] = []
        for entry in pending:
            copy = str(backup.copy_of(entry))
            if entry.location == Location("config", "kdeglobals") and entry.present:
                scheme = self.kde.read(copy, "General", "ColorScheme")
                if scheme and scheme != active.color_scheme:
                    steps.append(
                        Step(f"aplicar esquema de cores {scheme}", partial(self.kde.apply_color_scheme, scheme))
                    )
            if entry.location == Location("config", "plasmarc"):
                theme = (
                    self.kde.read(copy, "Theme", "name", default=DEFAULT_DESKTOP_THEME)
                    if entry.present
                    else DEFAULT_DESKTOP_THEME
                )
                if theme != active.desktop_theme:
                    steps.append(Step(f"aplicar tema do Plasma {theme}", partial(self.kde.apply_desktop_theme, theme)))
        return steps

    def restore(self, backup_id: str | None = None, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            if backup_id is None:
                valid = [item for _, item in list_backups(self.roots) if isinstance(item, Backup)]
                if not valid:
                    raise InstallError(f"nenhum backup válido em {backups_dir(self.roots)}")
                backup = valid[-1]
            else:
                backup = load_backup(self.roots, backup_id)
            pending = [entry for entry in backup.entries if not current_matches(self.roots, entry)]
            if not pending:
                self._say(f"Nada a restaurar: os arquivos já estão como no backup {backup.id}.")
                return 0
            self._require_tools()
            steps = self._restore_steps(backup, pending)
            shell_files = [entry for entry in pending if entry.location in LAYOUT_FILES]

            self._say(f"Restaurar o backup {backup.id} ({backup.created}, {backup.reason}):")
            for entry in pending:
                where = self.roots.display(entry.location)
                self._say(f"  - {where}: " + ("restaurar" if entry.present else "remover (não existia no backup)"))
            for step in steps:
                self._say(f"  - sessão: {step.description}")
            if shell_files:
                self._say("  - sessão: parar e iniciar o Plasma para recarregar os painéis")
            self._say("O estado atual desses arquivos vai antes para um novo backup.")
            if (code := self._gate(dry_run)) is not None:
                return code

            before = create_backup(self.roots, [entry.location for entry in pending], f"antes de restaurar {backup.id}")
            self._say(f"Backup do estado atual: {before.id}")
            warnings: list[str] = []
            for step in steps:
                self._say(f"Aplicando: {step.description}")
                try:
                    step.run()
                except InstallError as exc:
                    warnings.append(str(exc))
            for entry in pending:
                if entry not in shell_files:
                    restore_entry(self.roots, backup, entry)
            if shell_files:
                self._restore_shell_files(backup, shell_files)
            for warning in warnings:
                self._say(f"Aviso: {warning}")
            self._say(f"Concluído. Para desfazer: restore {before.id}")
            self._say("Atalhos e efeitos do KWin podem exigir sair e entrar na sessão.")
            return 0

    # --- leitura -----------------------------------------------------------

    def status_data(self) -> dict[str, object]:
        """O mesmo que `status`, para programas (o editor): só leitura, nada da sessão do Plasma."""
        state = load_state(self.roots)
        applied = {
            "layout": bool(state and state.layout),
            "fonts": state is not None and state.fonts is not None,
            "wallpaper": state is not None and state.wallpaper is not None,
            "cursors": state is not None and state.cursors is not None,
        }
        for settings in SETTINGS_SETS.values():
            applied[settings.name] = state is not None and getattr(state, settings.name) is not None
        valid = [item for _, item in list_backups(self.roots) if isinstance(item, Backup)]
        return {
            "installed": state is not None,
            "theme": (state.theme or "") if state else None,
            "status": state.status if state else None,
            "mode": state.mode if state else None,
            "components": list(state.components) if state else [],
            "applied": applied,
            "backups": len(valid),
        }

    def status(self) -> int:
        state = load_state(self.roots)
        if state is None:
            self._say("Nenhum tema do Matiz instalado.")
        else:
            self._say(
                f"{self._theme_name(state)}: {state.status}, modo {state.mode}, "
                f"{len(state.files)} arquivo(s); componentes: {', '.join(state.components)}"
            )
            if state.status == IN_PROGRESS:
                self._say("A última operação foi interrompida: repita `install` para concluir ou use `uninstall`.")
            if state.theme is None:
                self._say(
                    f"Registro de antes dos temas: `install --mode {state.mode}` troca o tema pelo {DEFAULT_THEME}."
                )
            if state.layout:
                self._say(f"Layout: aplicado; `layout revert` volta ao backup {state.layout}.")
            else:
                self._say("Layout: não aplicado por este instalador.")
            if state.fonts is not None:
                self._say("Fontes: Inter e JetBrains Mono em todos os aplicativos; `fonts revert` volta às anteriores.")
            if state.wallpaper is not None:
                self._say("Papel de parede: o do tema; `wallpaper revert` volta ao anterior.")
            if state.cursors is not None:
                self._say("Cursores: os do tema; `cursors revert` volta aos anteriores.")
            for settings in SETTINGS_SETS.values():
                if getattr(state, settings.name) is not None:
                    self._say(settings.status)
        if not self.kde.missing_tools(("kreadconfig6",)):
            active = self.kde.active()
            self._say(
                f"Aplicado agora: esquema {active.color_scheme or '(padrão)'}, tema do Plasma {active.desktop_theme}, "
                f"perfil do Konsole {active.konsole_profile or '(padrão)'}"
            )
        valid = [item for _, item in list_backups(self.roots) if isinstance(item, Backup)]
        self._say(f"Backups: {len(valid)}" + (f" (mais recente: {valid[-1].id})" if valid else ""))
        return 0

    def doctor(self) -> int:
        """Diagnóstico somente leitura. Sai com 1 se algo impede a instalação."""
        results: list[tuple[str, str]] = []
        desktop = self.env.get("XDG_CURRENT_DESKTOP", "")
        session = self.env.get("XDG_SESSION_TYPE", "") or "desconhecida"
        results.append(("ok" if "KDE" in desktop.split(":") else "aviso", f"desktop: {desktop or 'desconhecido'}"))
        results.append(("ok" if session in {"wayland", "x11"} else "aviso", f"sessão: {session}"))
        if self.kde.runner.which("plasmashell"):
            version = self.kde.runner.run(["plasmashell", "--version"]).stdout.strip().rpartition(" ")[2]
            verified = version == VERIFIED_PLASMA
            note = "" if verified else f" (verificado só no {VERIFIED_PLASMA})"
            results.append(("ok" if verified else "aviso", f"Plasma {version or 'desconhecido'}{note}"))
        else:
            results.append(("erro", "plasmashell não encontrado"))
        for tool in REQUIRED_TOOLS:
            found = self.kde.runner.which(tool)
            results.append(("ok" if found else "erro", f"{tool}: {found or 'ausente'}"))
        try:
            themes = build_themes(self.build_dir)
            for info in themes:
                artifacts = load_artifacts(self.build_dir, info.slug)
                names = ", ".join(f"{mode}: {artifacts.names[mode].color_scheme}" for mode in MODES)
                results.append(("ok", f"build verificado: {info.name} ({names})"))
        except InstallError as exc:
            results.append(("erro", str(exc)))
        for location in config_locations():
            try:
                self.roots.locate(location)
            except InstallError as exc:
                results.append(("erro", f"{exc} (o backup não pode copiá-lo)"))
        try:
            state = load_state(self.roots)
            if state is None:
                results.append(("ok", "instalação: nenhuma registrada"))
            else:
                level = "aviso" if state.status == IN_PROGRESS else "ok"
                results.append((level, f"instalação: {state.status}, modo {state.mode}"))
                if state.vitral is not None:
                    results += self._vitral_health()
        except InstallError as exc:
            results.append(("erro", str(exc)))
        invalid = [backup_id for backup_id, item in list_backups(self.roots) if not isinstance(item, Backup)]
        if invalid:
            results.append(("aviso", f"backups inválidos: {', '.join(invalid)}"))
        if self.kde.runner.which("qdbus6"):
            blur = self.kde.runner.run(
                ["qdbus6", "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.isEffectLoaded", "blur"]
            )
            if blur.returncode == 0 and blur.stdout.strip() == "true":
                results.append(("ok", "blur do KWin ativo"))
            elif blur.returncode == 0:
                results.append(("aviso", "blur do KWin desligado: no modo Glass o Plasma usa as variantes opacas"))
            else:
                results.append(("info", "blur do KWin: não foi possível consultar"))
        if self.kde.runner.which("systemctl"):
            if self.kde.shell_running():
                results.append(("ok", f"plasmashell como serviço ({SHELL_SERVICE}): layout pode ser desfeito"))
            else:
                results.append(("aviso", f"{SHELL_SERVICE} inativo: `layout` fica indisponível"))
        else:
            results.append(("aviso", "systemctl ausente: `layout` fica indisponível"))
        for level, text in results:
            self._say(f"[{level}] {text}")
        return 1 if any(level == "erro" for level, _ in results) else 0


def _our_service(path: Path) -> bool:
    """O serviço D-Bus foi criado por `vitral apply` (com a marca de agora ou a de antes)."""
    return path.read_text(encoding="utf-8").startswith((SERVICE_HEADER, *LEGACY_SERVICE_HEADERS))


def _nothing() -> None:
    """Passo só de aviso: não há o que aplicar."""


def _component(name: str) -> Component:
    return next(component for component in COMPONENTS if component.id == name)


def _packages(paths: Iterable[str], component: Component) -> set[str]:
    """Os pacotes (pastas) de um componente entre os caminhos instalados ou a instalar."""
    return {package_of(path, component) for path in paths if component.owns(path)}
