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
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from functools import partial
from pathlib import Path, PurePosixPath
from typing import TextIO

from matiz.fsutil import atomic_write
from matiz.i18n import N_, _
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
# Texto com `{theme}`: exibido com `_(LEGACY_THEME).format(theme=DEFAULT_THEME)`.
LEGACY_THEME = N_(
    "o registro é de antes dos temas do Matiz, com o Graphite Blue; rode `install --mode <modo>` para trocá-lo "
    "pelo tema {theme} (o desfazer, `revert` e `uninstall`, funciona sem isso). Nada foi alterado."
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
# As chaves são as opções de `layout dock`; os valores, texto (traduzido onde é exibido).
# Motivo do backup que `layout revert` faz do layout desfeito. Fica gravado no backup, sem tradução:
# `restore` desse backup o reconhece e devolve ao registro o ponto de volta do layout.
LAYOUT_UNDONE_REASON = "antes de desfazer o layout ({id})"
LAYOUT_UNDONE = re.compile(r"antes de desfazer o layout \((?P<id>[^()]+)\)")
DOCK_POSITIONS = {"bottom": N_("embaixo"), "left": N_("à esquerda"), "right": N_("à direita")}
# Níveis do `doctor`: o valor (comparado) e o rótulo exibido.
DOCTOR_LEVELS = {"ok": N_("ok"), "info": N_("info"), "aviso": N_("aviso"), "erro": N_("erro")}

# Ações do plano de arquivos: o valor de `FileChange.action` é o texto original, traduzido só ao exibir.
CREATE = N_("criar")
UPDATE = N_("atualizar")
UNCHANGED = N_("idêntico")
ADOPT = N_("preexistente idêntico: manter (com backup)")
REPLACE = N_("preexistente: substituir (original no backup)")
OVERWRITE = N_("instalado e editado: sobrescrever (editado no backup)")
REMOVE = N_("remover (não faz mais parte do tema)")
ABANDON = N_("editado e fora do tema: deixar como está, sem gerenciar")
_WRITES = {CREATE, UPDATE, REPLACE, OVERWRITE}
_BACKUP = {ADOPT, REPLACE, OVERWRITE}
_PREEXISTING = {ADOPT, REPLACE}

ALREADY_ACTIVE = N_(
    "um tema do Matiz já está aplicado, mas não foi instalado por este instalador; "
    "o estado anterior não pode ser registrado. Volte ao tema anterior (por exemplo, em Configurações "
    "do Sistema) e remova as cópias manuais antes de instalar. Nada foi alterado."
)


@dataclass(frozen=True)
class SettingsSet:
    """Chaves de configuração que um comando `<name> apply` grava e `<name> revert` desfaz.

    Os valores vêm de um arquivo gerado (installer/*.kconfig, seções "arquivo:grupo").
    Os anteriores ficam no registro, no campo de mesmo nome (`State.decoration`, `State.dolphin`).
    Os textos (label, applying, applied, reverted, status, tools_source, tools_fix) são marcados com
    `N_` e traduzidos onde são exibidos.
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
    label=N_("Decoração"),
    applying=N_("Usar a decoração Breeze do tema nas janelas:"),
    applied=N_("Concluído: decoração aplicada."),
    reverted=N_("Concluído: decoração anterior restaurada."),
    status=N_("Decoração: Breeze do tema; `decoration revert` volta à anterior."),
    reconfigure_kwin=True,
)
DOLPHIN = SettingsSet(
    name="dolphin",
    build_file=DOLPHIN_SETTINGS,
    keys=DOLPHIN_KEYS,
    label=N_("Dolphin"),
    applying=N_("Usar os ajustes do tema no Dolphin (valem ao reabrir as janelas do Dolphin):"),
    applied=N_("Concluído: ajustes do Dolphin aplicados."),
    reverted=N_("Concluído: ajustes anteriores do Dolphin restaurados."),
    status=N_("Dolphin: ajustes do tema; `dolphin revert` volta aos anteriores."),
    reconfigure_kwin=False,
)
STYLE = SettingsSet(
    name="style",
    build_file=STYLE_SETTINGS,
    keys=STYLE_KEYS,
    label=N_("Estilo"),
    applying=N_("Usar o estilo Kvantum e os ícones do tema (valem ao reabrir os aplicativos):"),
    applied=N_("Concluído: estilo e ícones aplicados. Reabra os aplicativos (o Dolphin, por exemplo) para ver."),
    reverted=N_("Concluído: estilo e ícones anteriores restaurados; valem ao reabrir os aplicativos."),
    status=N_("Estilo: Kvantum com o tema do modo e ícones do tema; `style revert` volta aos anteriores."),
    reconfigure_kwin=False,
    components=("icons", "kvantum"),
    tools=(KVANTUM_TOOL,),
    availability=(
        (("kdeglobals", "Icons", "Theme"), "icon-theme"),
        (("Kvantum/kvantum.kvconfig", "General", "theme"), "kvantum-theme"),
    ),
    tools_source=N_("pacote kvantum"),
    tools_fix=N_("instale-o pelo gerenciador de pacotes e tente de novo"),
    mode_keys=STYLE_MODE_KEYS,
)
VITRAL = SettingsSet(
    name="vitral",
    build_file=VITRAL_SETTINGS,
    keys=VITRAL_KEYS,
    label=N_("Gerenciador de arquivos"),
    applying=N_('Usar o Vitral como gerenciador de arquivos padrão (pastas e "mostrar na pasta" dos aplicativos):'),
    applied=N_("Concluído: o Vitral é o gerenciador de arquivos padrão."),
    reverted=N_("Concluído: o gerenciador de arquivos anterior voltou a ser o padrão."),
    status=N_("Gerenciador de arquivos: Vitral; `vitral revert` volta ao anterior."),
    reconfigure_kwin=False,
    components=("vitral",),
    tools=("vitral",),
    tools_source=N_("o próprio Vitral"),
    tools_fix=N_("compile e instale com `make vitral vitral-install` (~/.local/bin precisa estar no PATH)"),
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
    label=N_("Tela de abertura"),
    applying=N_("Usar a tela de abertura do tema (aparece no próximo login):"),
    applied=N_("Concluído: tela de abertura aplicada; aparece no próximo login."),
    reverted=N_("Concluído: tela de abertura anterior restaurada."),
    status=N_("Tela de abertura: a do tema; `splash revert` volta à anterior."),
    reconfigure_kwin=False,
    components=("global-theme",),
    tools=(SPLASH_TOOL,),
    tools_source=N_("pacote plasma-workspace"),
    tools_fix=N_("instale o plasma-workspace pelo gerenciador de pacotes e tente de novo"),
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
        raise InstallError(_("posição do dock desconhecida: {position!r}").format(position=position))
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


# O menu de aplicativos padrão do Plasma e o lançador do Matiz, que `layout launcher` troca.
KICKOFF = "org.kde.plasma.kickoff"
LAUNCHER = "org.graphiteblue.launcher"
LAUNCHER_REASON = "antes de trocar o menu de aplicativos pelo lançador"
_INI_GROUP = re.compile(r"^\[(.*)\]\s*$")
_CONTAINMENT = re.compile(r"Containments\]\[\d+")
_APPLET = re.compile(r"(?P<containment>Containments\]\[\d+)\]\[Applets\]\[\d+")


def _lines(text: str) -> list[str]:
    """As linhas de `text`, com o fim de cada uma, quebradas só em `\\n`.

    `str.splitlines` também quebra em U+2028, U+0085 e outros, que o KConfig grava como estão
    dentro de um valor (o nome de uma cidade, por exemplo).
    """
    return re.findall(r"[^\n]*\n|[^\n]+$", text)


def swap_launcher(text: str) -> tuple[str, int]:
    """Troca, no texto do appletsrc, o tipo dos Kickoff dos painéis pelo lançador do Matiz.

    Só a linha `plugin=` muda: o id do widget fica, e com ele a posição na barra, o atalho global
    e a configuração (o lançador lê as mesmas chaves). Devolve o texto novo e quantos trocou.
    """
    lines = _lines(text)
    panels: set[str] = set()
    group = ""
    for line in lines:
        if match := _INI_GROUP.match(line):
            group = match.group(1)
        elif _CONTAINMENT.fullmatch(group) and line.rstrip("\r\n") == "plugin=org.kde.panel":
            panels.add(group)
    swapped = 0
    group = ""
    for number, line in enumerate(lines):
        if match := _INI_GROUP.match(line):
            group = match.group(1)
            continue
        applet = _APPLET.fullmatch(group)
        if applet and applet.group("containment") in panels and line.rstrip("\r\n") == f"plugin={KICKOFF}":
            lines[number] = f"plugin={LAUNCHER}" + line[len(line.rstrip("\r\n")) :]
            swapped += 1
    return "".join(lines), swapped


# O lado direito da barra (ADR 0011): a bandeja do Plasma sai, com os applets dela, e a do Matiz
# (apps em segundo plano, área de transferência e KDE Connect) entra no lugar dela, com os widgets
# de status logo depois. Os ícones de rede e de som de antes saem: as configurações rápidas (a
# pílula, como no GNOME) fazem o que eles faziam. Depois do relógio do Matiz vem o sino. Os avisos
# de notificação na tela têm um dono só: o sino do Matiz, quando nenhum applet de notificações do
# Plasma sobra (numa bandeja de outro painel, por exemplo), ou o applet do Plasma, e aí nenhum sino
# os liga. O relógio recebe a fonte do widget de Clima para o rodapé do popup. Só em painéis com o
# relógio do Matiz.
SYSTEMTRAY = "org.kde.plasma.systemtray"
PLASMA_NOTIFICATIONS = "org.kde.plasma.notifications"
TOPCLOCK = "org.graphiteblue.topclock"
NOTIFICATIONS = "org.graphiteblue.notifications"
WEATHER = "org.graphiteblue.weather"
QUICK_SETTINGS = "org.graphiteblue.controlcenter"
STATUS_WIDGETS = (QUICK_SETTINGS,)
MERGED_WIDGETS = ("org.graphiteblue.connection", "org.graphiteblue.sound")
LEAD_WIDGETS = ("org.graphiteblue.appicons",)
# Na ponta direita da barra, depois do sino: a engrenagem com as ações da sessão (saíram do menu
# "Sistema").
POWER = "org.graphiteblue.power"
POPUPS_KEY = "notificationPopups"
WEATHER_KEY = "weatherSource"
TRAY_REASON = "antes de trocar a bandeja do Plasma pela do Matiz"
_NUMBERED = re.compile(r"(?:Containments|Applets)\]\[(\d+)")


@dataclass
class _Ini:
    """Um arquivo INI do KDE (o appletsrc) lido em grupos, para editar sem perder o resto do texto."""

    lines: list[str]
    newline: str
    # Nome do grupo, linha do cabeçalho e linha onde o próximo começa.
    groups: list[tuple[str, int, int]]

    @classmethod
    def parse(cls, text: str) -> _Ini:
        newline = "\r\n" if "\r\n" in text else "\n"
        lines = _lines(text)
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += newline
        starts = [(m.group(1), number) for number, line in enumerate(lines) if (m := _INI_GROUP.match(line))]
        ends = [number for _, number in starts[1:]] + ([len(lines)] if starts else [])
        return cls(lines, newline, [(name, start, end) for (name, start), end in zip(starts, ends, strict=True)])

    def value(self, group: str, key: str) -> str | None:
        for name, start, end in self.groups:
            if name == group:
                for line in self.lines[start + 1 : end]:
                    if line.split("=", 1)[0] == key:
                        return line.rstrip("\r\n").partition("=")[2]
        return None

    def names(self) -> list[str]:
        return [name for name, _, _ in self.groups]

    def render(self, drop: set[str], updates: Mapping[str, Mapping[str, str | None]], extra: Sequence[str]) -> str:
        """O texto sem os grupos de `drop`, com as chaves de `updates` trocadas e `extra` no fim.

        Uma chave com valor None sai do grupo.
        """
        nl = self.newline
        out = self.lines[: self.groups[0][1]] if self.groups else list(self.lines)
        for name, start, end in self.groups:
            if name in drop:
                continue
            block = self.lines[start:end]
            if name in updates:
                body = [line for line in block[1:] if line.split("=", 1)[0] not in updates[name]]
                while body and not body[-1].strip():
                    body.pop()
                block = [block[0], *body, *(f"{k}={v}{nl}" for k, v in updates[name].items() if v is not None), nl]
            out += block
        appended = [
            *(
                line
                for name, keys in updates.items()
                if name not in self.names()
                for line in (f"[{name}]", *(f"{k}={v}" for k, v in keys.items() if v is not None), "")
            ),
            *extra,
        ]
        while appended and not appended[-1]:
            appended.pop()
        if appended and out and out[-1].strip():
            out.append(nl)
        out += [line + nl for line in appended]
        return "".join(out)


def _ini_list(value: str | None, separator: str = ",") -> list[str]:
    return [item for item in (value or "").split(separator) if item]


def _weather_source(ini: _Ini, plugin_of: Mapping[str, str | None]) -> str:
    """A fonte do primeiro widget de Clima do Matiz configurado, ou vazio."""
    for name, plugin in plugin_of.items():
        if plugin == WEATHER and _APPLET.fullmatch(name):
            source = ini.value(f"{name}][Configuration][General", "source")
            if source:
                return source
    return ""


def _hosts_plasma_notifications(ini: _Ini, name: str, plugin: str | None) -> bool:
    """Se o applet `name` mostra os avisos do Plasma: o de notificações, ou uma bandeja que o carrega.

    A bandeja carrega por conta própria os itens ligados por padrão que ainda não conhece
    (`knownItems`), e o de notificações é um deles (Plasma 6.8.4): uma bandeja sem a lista também conta.
    """
    if plugin == PLASMA_NOTIFICATIONS:
        return True
    if plugin != SYSTEMTRAY:
        return False
    general = f"{name}][General"
    return PLASMA_NOTIFICATIONS in _ini_list(ini.value(general, "extraItems")) or (
        PLASMA_NOTIFICATIONS not in _ini_list(ini.value(general, "knownItems"))
    )


# O que `plan_tray` muda, na ordem em que o `layout tray` conta, com o texto de cada mudança.
TRAY_CHANGE_TEXTS = {
    "tray": N_("a bandeja do Plasma e os itens dela saem da barra"),
    "lead": N_("bandeja do Matiz no lugar: apps em segundo plano, área de transferência, KDE Connect"),
    "pill": N_("configurações rápidas do Matiz (rede, som e energia) entre a bandeja e o relógio"),
    "merged": N_("os ícones separados de rede e de som saem: a pílula das configurações rápidas os substitui"),
    "bell": N_("sino de notificações depois do relógio"),
    "popups-on": N_("os avisos de notificação na tela passam a ser do sino"),
    "popups-plasma": N_(
        "os avisos na tela ficam com o applet de notificações do Plasma que sobrou; o sino não os mostra"
    ),
    "popups-extra": N_("um sino a mais deixa de mostrar os avisos na tela: só um os mostra"),
    "weather": N_("clima do widget de Clima no rodapé do relógio"),
    "power": N_("engrenagem na ponta direita da barra: bloquear a tela, sair, reiniciar e desligar"),
}
TRAY_CHANGES = tuple(TRAY_CHANGE_TEXTS)


@dataclass(frozen=True)
class TrayPlan:
    """O appletsrc com a barra arrumada: o texto, os painéis e o que mudou."""

    text: str
    panels: int
    changes: tuple[str, ...]


def plan_tray(text: str) -> TrayPlan:
    """Arruma, no texto do appletsrc, cada painel com o relógio do Matiz.

    Toda bandeja do Plasma do painel sai com os grupos dela (os applets de dentro e a configuração);
    a do Matiz e os widgets de status que faltam entram no lugar da primeira (sem bandeja, antes do
    relógio). Os ícones de rede e de som saem, com a configuração deles; sem a pílula das
    configurações rápidas, ela entra no lugar do primeiro deles. Sem o sino do Matiz, ele entra
    depois do relógio. Os avisos na tela ficam com um sino só, e só se nenhum applet de
    notificações do Plasma sobrar no arquivo. O relógio sem fonte de clima recebe a do widget de
    Clima, se houver. A engrenagem da sessão fica na ponta direita: entra lá, se faltar, ou vai para
    lá. Idempotente; mantém o fim de linha.
    """
    ini = _Ini.parse(text)
    plugin_of = {name: ini.value(name, "plugin") for name in ini.names()}
    panels = [name for name, plugin in plugin_of.items() if _CONTAINMENT.fullmatch(name) and plugin == "org.kde.panel"]
    weather = _weather_source(ini, plugin_of)
    # Um id novo não repete nem um grupo nem um id que sobrou numa ordem (AppletOrder) sem grupo.
    ordered = [
        int(i)
        for name in plugin_of
        if name.endswith("][General")
        for i in _ini_list(ini.value(name, "AppletOrder"), ";")
        if i.isdigit()
    ]
    next_id = max((int(n) for name in plugin_of for n in _NUMBERED.findall(name)), default=0) + 1
    next_id = max(next_id, max(ordered, default=0) + 1)
    drop: set[str] = set()
    updates: dict[str, dict[str, str | None]] = {}
    added: list[str] = []
    touched: set[str] = set()
    changes: set[str] = set()
    # Os sinos de todo o arquivo (painéis e áreas de trabalho), na ordem dele: (contêiner, grupo de
    # configuração, se já existia).
    bells: list[tuple[str, str, bool]] = [
        (match.group("containment"), f"{name}][Configuration][General", True)
        for name, plugin in plugin_of.items()
        if plugin == NOTIFICATIONS
        and (match := _APPLET.fullmatch(name))
        # Um sino órfão (sem contêiner) o Plasma não carrega: não conta.
        and match.group("containment") in plugin_of
    ]

    clock_panels: set[str] = set()

    def owned(name: str, group: str) -> bool:
        return name == group or name.startswith(group + "][")

    for panel in panels:
        pattern = re.compile(re.escape(panel) + r"\]\[Applets\]\[(\d+)")
        applets = {name: plugin for name, plugin in plugin_of.items() if pattern.fullmatch(name)}
        clock = next((name for name, plugin in applets.items() if plugin == TOPCLOCK), None)
        if clock is None:
            continue
        trays = [name for name, plugin in applets.items() if plugin == SYSTEMTRAY]
        merged = [name for name, plugin in applets.items() if plugin in MERGED_WIDGETS]
        clock_settings = f"{clock}][Configuration][General"
        present = set(applets.values())
        missing = [widget for widget in (*LEAD_WIDGETS, *STATUS_WIDGETS) if widget not in present]
        needs_bell = NOTIFICATIONS not in present
        needs_weather = bool(weather) and not ini.value(clock_settings, WEATHER_KEY)
        power = next((name.rsplit("[", 1)[1] for name, plugin in applets.items() if plugin == POWER), None)
        order = _ini_list(ini.value(f"{panel}][General", "AppletOrder"), ";")
        needs_power = power is None or not order or order[-1] != power
        clock_panels.add(panel)
        # Os avisos já foram do relógio: a chave dele sai junto com outra mudança (sozinha, o
        # relógio novo não a lê, e não vale parar o Plasma por ela).
        stale_popups = ini.value(clock_settings, POPUPS_KEY) is not None
        if not (trays or merged or missing or needs_bell or needs_weather or needs_power):
            continue
        if not order:
            order = sorted((m.group(1) for name in applets if (m := pattern.fullmatch(name))), key=int)
        clock_id = clock.rsplit("[", 1)[1]
        if clock_id not in order:
            order.append(clock_id)
        new_widgets: list[tuple[str, str]] = []
        status_ids = [name.rsplit("[", 1)[1] for name, plugin in applets.items() if plugin in STATUS_WIDGETS]
        if merged:
            drop.update(name for name in plugin_of for old in merged if owned(name, old))
            merged_ids = [name.rsplit("[", 1)[1] for name in merged]
            at = min((order.index(i) for i in merged_ids if i in order), default=order.index(clock_id))
            order = [i for i in order if i not in merged_ids]
            changes.add("merged")
            if QUICK_SETTINGS in missing:
                missing.remove(QUICK_SETTINGS)
                status_ids.append(str(next_id))
                order.insert(at, str(next_id))
                new_widgets.append((str(next_id), QUICK_SETTINGS))
                changes.add("pill")
                next_id += 1
        tray_ids = [name.rsplit("[", 1)[1] for name in trays]
        if trays:
            drop.update(name for name in plugin_of for tray in trays if owned(name, tray))
            changes.add("tray")
        # Sem bandeja, os que faltam entram antes da pílula, se houver, ou do relógio.
        fallback = min(order.index(i) for i in (clock_id, *status_ids) if i in order)
        at = min((order.index(i) for i in tray_ids if i in order), default=fallback)
        order = [i for i in order if i not in tray_ids]
        ids = [str(next_id + i) for i in range(len(missing))]
        next_id += len(missing)
        order[at:at] = ids
        new_widgets += zip(ids, missing, strict=True)
        changes.update("lead" if widget in LEAD_WIDGETS else "pill" for widget in missing)
        if needs_bell:
            bell_id = str(next_id)
            next_id += 1
            order.insert(order.index(clock_id) + 1, bell_id)
            new_widgets.append((bell_id, NOTIFICATIONS))
            bells.append((panel, f"{panel}][Applets][{bell_id}][Configuration][General", False))
            changes.add("bell")
        if needs_weather:
            updates.setdefault(clock_settings, {})[WEATHER_KEY] = weather
            changes.add("weather")
        if power is None:
            power = str(next_id)
            next_id += 1
            new_widgets.append((power, POWER))
        if order[-1:] != [power]:
            order = [i for i in order if i != power] + [power]
            changes.add("power")
        if stale_popups:
            updates.setdefault(clock_settings, {})[POPUPS_KEY] = None
        updates.setdefault(f"{panel}][General", {})["AppletOrder"] = ";".join(order)
        for widget_id, widget in new_widgets:
            added += [f"[{panel}][Applets][{widget_id}]", "immutability=1", f"plugin={widget}", ""]
        touched.add(panel)

    # Um dono só para os avisos: o applet do Plasma que sobrar, ou um sino: o que já os mostrava, senão
    # o de uma barra com o relógio do Matiz (a mesma escolha do script de layout), senão o primeiro.
    # Só contam applets de um contêiner que existe: um grupo órfão o Plasma não carrega.
    plasma_left = any(
        _hosts_plasma_notifications(ini, name, plugin)
        for name, plugin in plugin_of.items()
        if (match := _APPLET.match(name)) and match.group("containment") in plugin_of and name not in drop
    )
    showing = [bell for bell in bells if bell[2] and ini.value(bell[1], POPUPS_KEY) == "true"]
    in_bar = [bell for bell in bells if bell[0] in clock_panels]
    owner = None if plasma_left or not bells else (showing or in_bar or bells)[0]
    for panel, settings, existed in bells:
        current = ini.value(settings, POPUPS_KEY) if existed else None
        wanted = "true" if (panel, settings, existed) == owner else None
        if current == wanted or (wanted is None and current in (None, "false")):
            continue
        updates.setdefault(settings, {})[POPUPS_KEY] = wanted
        changes.add("popups-on" if wanted else "popups-plasma" if plasma_left else "popups-extra")
        touched.add(panel)
    if not touched:
        return TrayPlan(text, 0, ())
    result = ini.render(drop, updates, added)
    return TrayPlan(
        result if text.endswith(("\n", "\r")) else result.rstrip("\r\n"),
        len(touched),
        tuple(change for change in TRAY_CHANGES if change in changes),
    )


def rebuild_tray(text: str) -> tuple[str, int]:
    """O texto de `plan_tray` e quantos painéis mudaram."""
    plan = plan_tray(text)
    return plan.text, plan.panels


def _key_sequence(value: object) -> KeySequence:
    """Uma sequência guardada no registro (lista de quatro inteiros)."""
    if not (isinstance(value, list) and len(value) == 4 and all(type(k) is int for k in value)):
        raise InstallError(_("registro: atalho inválido: {value!r}; nada foi alterado").format(value=value))
    return (value[0], value[1], value[2], value[3])


def _stored_keys(value: str | None) -> list[KeySequence]:
    """Atalhos guardados no registro, em JSON; um registro corrompido é recusado antes de qualquer mudança."""
    try:
        stored = json.loads(value or "[]")
    except ValueError:
        raise InstallError(_("registro: atalhos ilegíveis: {value!r}; nada foi alterado").format(value=value)) from None
    if not isinstance(stored, list):
        raise InstallError(_("registro: atalhos ilegíveis: {value!r}; nada foi alterado").format(value=value))
    return [_key_sequence(seq) for seq in stored]


def _describe_keys(value: str | None) -> str:
    keys = _stored_keys(value)
    if not keys:
        return _("nenhum atalho")
    names = ["Meta+E" if seq == META_E else _("sequência {keys}").format(keys=list(seq)) for seq in keys]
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
            raise InstallError(_(LEGACY_THEME).format(theme=DEFAULT_THEME))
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
            raise InstallError(
                _("ferramentas do KDE ausentes: {tools}; nada foi alterado").format(tools=", ".join(missing))
            )

    def _lock(self, dry_run: bool) -> AbstractContextManager[None]:
        """Simulações só leem: não criam nem a pasta de estado."""
        return nullcontext() if dry_run else locked(self.roots)

    def _gate(self, dry_run: bool) -> int | None:
        """`None` para seguir; senão, o código de saída."""
        if dry_run:
            self._say(_("Simulação: nada foi alterado."))
            return 0
        if not self.confirm(_("Continuar?")):
            self._say(_("Cancelado: nada foi alterado."))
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
                    _("componentes desconhecidos: {unknown} (válidos: {valid})").format(
                        unknown=", ".join(unknown), valid=", ".join(COMPONENT_IDS)
                    )
                )
            selected = [c for c in COMPONENT_IDS if c in components]
        else:
            selected = list(state.components) if state else list(COMPONENT_IDS)
        if state and not set(state.components) <= set(selected):
            raise InstallError(_("para retirar componentes, use `uninstall` e instale de novo; nada foi alterado"))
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
                        _("{path}: foi editado depois da instalação; use --force para sobrescrever").format(
                            path=self._show(path)
                        )
                    )
            elif replace_existing:
                changes.append(FileChange(path, REPLACE, data))
            else:
                blocked.append(
                    _(
                        "{path}: já existe e não foi instalado pelo Matiz; "
                        "use --replace-existing (o original vai para o backup e volta no uninstall)"
                    ).format(path=self._show(path))
                )
        for path in sorted(set(owned) - set(desired)):
            target = self._data(path)
            if target.exists():
                same = sha256(target.read_bytes()) == owned[path]
                changes.append(FileChange(path, REMOVE if same else ABANDON))
        return changes, blocked

    def _apply_steps(
        self,
        texts: tuple[str, str],
        target: str,
        sibling: str,
        active: str | None,
        changed: bool,
        apply: Callable[[str], None],
    ) -> list[Step]:
        """`texts`: as descrições (já traduzidas) de aplicar, com {target} e {active}, e de reaplicar,
        com {target} e {sibling}."""
        applying, reapplying = texts
        if active != target:
            description = applying.format(target=target, active=active or _("nenhum"))
            return [Step(description, partial(apply, target))]
        if not changed:
            return []

        # As ferramentas do Plasma ignoram um nome já aplicado: passar pelo outro modo força a releitura.
        def reapply() -> None:
            apply(sibling)
            apply(target)

        return [Step(reapplying.format(target=target, sibling=sibling), reapply)]

    def _activation(
        self, mode: str, selected: Sequence[str], artifacts: Artifacts, active: ActiveNames, written: set[str]
    ) -> list[Step]:
        names, other = artifacts.names[mode], artifacts.names[other_mode(mode)]
        steps: list[Step] = []
        if "color-scheme" in selected:
            changed = f"color-schemes/{names.color_scheme}.colors" in written
            steps += self._apply_steps(
                (
                    _("aplicar esquema de cores {target} (atual: {active})"),
                    _("reaplicar esquema de cores {target} (passando por {sibling} para recarregar)"),
                ),
                names.color_scheme,
                other.color_scheme,
                active.color_scheme,
                changed,
                self.kde.apply_color_scheme,
            )
        if "plasma-theme" in selected:
            prefix = f"plasma/desktoptheme/{names.desktop_theme}/"
            steps += self._apply_steps(
                (
                    _("aplicar tema do Plasma {target} (atual: {active})"),
                    _("reaplicar tema do Plasma {target} (passando por {sibling} para recarregar)"),
                ),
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
            steps.append(
                Step(_("atualizar o cache de fontes (fc-cache)"), partial(self.kde.refresh_fonts, str(folder)))
            )
        if "konsole" in selected and active.konsole_profile != names.konsole_profile:
            profile = names.konsole_profile
            steps.append(
                Step(
                    _("definir {profile} como perfil padrão do Konsole (vale para novas janelas)").format(
                        profile=profile
                    ),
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
                        _("{file} [{group}] {key} = {value} (modo {mode})").format(
                            file=file, group=group, key=key, value=value, mode=mode
                        ),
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
                    raise InstallError(
                        _("{file}: falta [{group}] {key}; rode `make build`. Nada foi alterado.").format(
                            file=FONT_SETTINGS, group=group, key=key
                        )
                    )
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
            description = _("aplicar os cursores {target} (atual: {current})").format(target=target, current=current)
            steps.append(Step(description, partial(self._switch_cursor, target)))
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
                description = _("{file} [{group}] {key} = {value} (atual: {current})").format(
                    file=file, group=group, key=key, value=replacement, current=value
                )
                steps.append(Step(description, write))
        wallpaper = _component("wallpaper")
        old, new = _packages(state.files, wallpaper), _packages(desired, wallpaper)
        if len(new) == 1 and old - new:
            self._require_tools(("qdbus6",))
            name = next(iter(new))
            stale = frozenset(self._package_uri(package) for package in old - new)
            steps.append(
                Step(
                    _(
                        "papel de parede {name} nas áreas de trabalho e na tela de bloqueio que usam o do tema anterior"
                    ).format(name=name),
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
            [
                _("{count} a criar").format(count=counts[CREATE]),
                _("{count} a atualizar").format(count=counts[UPDATE]),
                _("{count} idêntico(s)").format(count=counts[UNCHANGED]),
            ]
        )
        roots = sorted({location_of(c.path).root for c in changes}, key=("data", "home").index)
        shown = [self.roots.display(Location(root, ".")) for root in roots] or ["~/.local/share"]
        # Só há duas raízes: os dados ($XDG_DATA_HOME) e a pasta pessoal.
        where = shown[0] if len(shown) == 1 else _("{first} e {second}").format(first=shown[0], second=shown[1])
        self._say(_("Arquivos em {where}: {summary}").format(where=where, summary=summary))
        for change in changes:
            if change.action not in counts:
                self._say(f"  - {self._show(change.path)}: {_(change.action)}")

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
            raise InstallError(_("modo desconhecido: {mode!r}").format(mode=mode))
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
                _(
                    "trocar de tema exige aplicar na sessão: sem isso, o Plasma ficaria apontando para os arquivos "
                    "do tema que sai. Repita sem --no-apply. Nada foi alterado."
                )
            )
        selected = self._select(components, state)
        desired = artifacts.desired(mode, selected)
        self._require_tools(REQUIRED_TOOLS if apply else ("kreadconfig6",))
        active = self.kde.active()
        if state is None:
            if _uses(active, names_in(p for files in artifacts.files.values() for p in files)):
                raise InstallError(_(ALREADY_ACTIVE))
            previous = Previous(active.color_scheme, active.desktop_theme, active.konsole_profile)
        else:
            previous = state.previous
        changes, blocked = self._file_changes(desired, state, replace_existing=replace_existing, force=force)
        if blocked:
            raise InstallError(
                _("instalação recusada; nada foi alterado:") + "\n" + "\n".join(f"  - {b}" for b in blocked)
            )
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
            self._say(
                _("Nada a fazer: {theme} {mode} já está instalado e atualizado.").format(
                    theme=theme.name, mode=mode.title()
                )
            )
            return 0

        if switching and state is not None:
            heading = _("Trocar o tema {old} por {theme} {mode}: {components}")
        elif state:
            heading = _("Atualizar {theme} {mode}: {components}")
        else:
            heading = _("Instalar {theme} {mode}: {components}")
        old = self._theme_name(state) if switching and state is not None else ""
        self._say(heading.format(old=old, theme=theme.name, mode=mode.title(), components=", ".join(selected)))
        self._say_changes(changes)
        if to_backup:
            if state is None:
                backup_text = _(
                    "Backup de {count} arquivo(s) (inclui as configurações de aparência e layout) em {folder}"
                )
            else:
                backup_text = _("Backup de {count} arquivo(s) em {folder}")
            self._say(backup_text.format(count=len(to_backup), folder=backups_dir(self.roots)))
        if steps:
            self._say(_("Na sessão do Plasma:"))
            for step in steps:
                self._say(f"  - {step.description}")
        elif not apply:
            self._say(_("Na sessão do Plasma: nada (--no-apply)."))
        if (
            state is not None
            and state.wallpaper is not None
            and not switching
            and any(c.action != UNCHANGED and c.path.startswith("wallpapers/") for c in changes)
        ):
            # O Plasma guarda a imagem escolhida na pasta do pacote; o endereço não muda.
            self._say(_("O papel de parede atualizado aparece no próximo login."))
        if switching and state is not None and state.layout:
            self._say(
                _(
                    "Layout: os painéis ficam como estão, e os widgets passam a usar as cores do tema novo "
                    "(`layout apply` aplica o arranjo do tema novo)."
                )
            )
        if switching:
            self._say(_("Os pontos de volta continuam os de antes do primeiro `install` e de cada `apply`."))
        grown = [name for name, record in completed.items() if state is not None and record != getattr(state, name)]
        if grown:
            self._say(
                _("Chaves novas desde o `apply` ficam registradas antes de gravadas: {names}.").format(
                    names=", ".join(grown)
                )
            )
        if stale:
            self._say(
                _(
                    "Atenção: estas chaves continuam no modo anterior e apontam para arquivos que saem; "
                    "repita `install --mode {mode}` sem --no-apply para acertá-las:"
                ).format(mode=mode)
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
            self._say(_("Backup criado: {id}").format(id=made.id))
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
                self._say(_("Aplicando: {step}").format(step=step.description))
                step.run()
        except InstallError as exc:
            failed = _("arquivos instalados, mas a aplicação na sessão falhou: {error}").format(error=exc)
            if switching:
                # A troca ficou pela metade: o registro continua "em andamento", e a próxima execução,
                # para o tema novo ou de volta ao anterior, reaplica tudo (`reapply`).
                save_state(self.roots, journal)
                advice = _(
                    "Repita `install --theme {theme} --mode {mode}` para concluir a troca, "
                    "`install --mode {mode}` para voltar ao tema anterior ou `uninstall` para desfazer."
                ).format(theme=theme.slug, mode=mode)
                raise InstallError(f"{failed}\n{advice}") from None
            journal.status = INSTALLED
            save_state(self.roots, journal)
            advice = _("Repita `install` para tentar de novo ou use `uninstall` para desfazer.")
            raise InstallError(f"{failed}\n{advice}") from None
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
        self._say(_("Concluído: {theme} {mode} instalado.").format(theme=theme.name, mode=mode.title()))
        if "konsole" in selected:
            self._say(_("Konsole: o perfil vale para janelas novas."))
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
            raise InstallError(
                _("backup {id} não contém o original de {path}").format(id=backup_id, path=self._show(path))
            )
        restore_entry(self.roots, backup, entry)

    def set_mode(self, mode: str, *, dry_run: bool = False) -> int:
        state = load_state(self.roots)
        if state is None:
            raise InstallError(_("nenhum tema do Matiz está instalado; use `install --mode`"))
        if state.theme is None and self.theme is None:
            # Trocar só o modo não pode trocar de tema sem aviso: a troca é com `install`.
            raise InstallError(_(LEGACY_THEME).format(theme=DEFAULT_THEME))
        return self.install(mode, state.components, dry_run=dry_run)

    # --- layout ------------------------------------------------------------

    def _require_state(self) -> State:
        state = load_state(self.roots)
        if state is None:
            raise InstallError(_("nenhum tema do Matiz está instalado; use `install` primeiro"))
        if state.status != INSTALLED:
            raise InstallError(_("a última operação foi interrompida; repita `install` antes de mexer no layout"))
        return state

    def _installed_layout(self, state: State) -> str:
        """O script de layout instalado, conferido com o sha256 do registro."""
        if "global-theme" not in state.components:
            listed = " ".join(f"--component {c}" for c in [*state.components, "global-theme"])
            raise InstallError(
                _(
                    "o layout faz parte do componente global-theme, que não está instalado; "
                    "use `install --mode {mode} {options}`. Nada foi alterado."
                ).format(mode=state.mode, options=listed)
            )
        path = self._theme_artifacts(state).names[state.mode].layout_script
        target = self._data(path)
        digest = state.files.get(path)
        if digest is None or not target.is_file() or sha256(target.read_bytes()) != digest:
            raise InstallError(
                _("{path}: ausente ou editado; repita `install`. Nada foi alterado.").format(path=self._show(path))
            )
        return target.read_text(encoding="utf-8")

    def _check_shell(self) -> None:
        self._require_tools(LAYOUT_TOOLS)
        if not self.kde.shell_running():
            raise InstallError(
                _(
                    "o plasmashell não está rodando como serviço do systemd ({service}); sem isso os painéis "
                    "não podem ser restaurados com segurança. Nada foi alterado."
                ).format(service=SHELL_SERVICE)
            )

    def _layout_entries(self, backup: Backup) -> list[Entry]:
        entries = [backup.entry(location) for location in LAYOUT_FILES]
        missing = [str(loc.path) for loc, entry in zip(LAYOUT_FILES, entries, strict=True) if entry is None]
        if missing:
            raise InstallError(
                _("backup {id} não contém {files}; nada foi alterado").format(id=backup.id, files=", ".join(missing))
            )
        return [entry for entry in entries if entry is not None]

    def _restore_shell_files(self, backup: Backup, entries: Sequence[Entry]) -> None:
        """Restaura arquivos que o plasmashell mantém em memória: com ele parado, senão ele os sobrescreve."""
        with self._shell_stopped():
            for entry in entries:
                restore_entry(self.roots, backup, entry)

    @contextmanager
    def _shell_stopped(self) -> Iterator[None]:
        """Para o plasmashell, se estiver rodando, e o inicia de novo no fim, mesmo após um erro."""
        running = self.kde.runner.which("systemctl") is not None and self.kde.shell_running()
        if running:
            self._say(_("Parando o Plasma (os painéis somem por alguns segundos)..."))
            self.kde.stop_shell()
        try:
            yield
        finally:
            if running:
                self._say(_("Iniciando o Plasma..."))
                try:
                    self.kde.start_shell()
                except InstallError as exc:
                    command = f"systemctl --user start {SHELL_SERVICE}"
                    advice = _("Inicie o Plasma com: {command}").format(command=command)
                    raise InstallError(f"{exc}\n{advice}") from None

    def layout_apply(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            script = self._installed_layout(state)
            self._check_shell()
            first = state.layout is None
            self._say(_("Aplicar o layout {theme} ({mode}):").format(theme=self._theme_name(state), mode=state.mode))
            self._say("  - " + _("troca todos os painéis pela barra superior e pelo dock"))
            self._say("  - " + _("troca os widgets de relógio, player, monitores e clima da área de trabalho"))
            self._say("  - " + _("mantém o wallpaper e os demais widgets"))
            if first:
                self._say(
                    _("Backup dos painéis em {folder}; `layout revert` volta a eles.").format(
                        folder=backups_dir(self.roots)
                    )
                )
            else:
                self._say(_("Ponto de retorno: backup {id} (`layout revert`).").format(id=state.layout))
            if (code := self._gate(dry_run)) is not None:
                return code

            if first:
                made = create_backup(self.roots, list(LAYOUT_FILES), "antes de aplicar o layout")
                state.layout = made.id
                state.backups.append(made.id)
                save_state(self.roots, state)
                self._say(_("Backup criado: {id}").format(id=made.id))
            self._say(_("Aplicando o layout no Plasma..."))
            # Duas chamadas: os widgets removidos só somem depois que o script termina, e os
            # novos desviariam deles (verificado no Plasma 6.8.4).
            cleared = False
            try:
                output = self.kde.evaluate_script(LAYOUT_CLEAR_ONLY + script)
                if LAYOUT_CLEARED in output:
                    cleared = True
                    output = self.kde.evaluate_script(script)
            except InstallError as exc:
                advice = _("O layout pode ter sido aplicado em parte; `layout revert` volta ao backup {id}.").format(
                    id=state.layout
                )
                raise InstallError(f"{exc}\n{advice}") from None
            if LAYOUT_DONE in output:
                self._say(_("Concluído: layout aplicado. A tecla Meta abre o lançador da barra superior."))
                self._say(_("O Clima pede a cidade na primeira vez (botão Configurar no cartão)."))
                return 0
            lines = output.splitlines()
            refused = [line.removeprefix(LAYOUT_FAILED) for line in lines if line.startswith(LAYOUT_FAILED)]
            if refused and not cleared:
                if first:
                    state.layout = None
                    save_state(self.roots, state)
                raise InstallError(
                    _("o Plasma não aplicou o layout: {reason}. Nada foi alterado.").format(reason=refused[0])
                )
            raise InstallError(
                _(
                    "o script de layout não confirmou a conclusão (saída: {output}); "
                    "`layout revert` volta ao backup {id}."
                ).format(output=output.strip() or _("vazia"), id=state.layout)
            )

    # --- Fontes globais -----------------------------------------------------------

    def _font_settings(self, state: State) -> dict[tuple[str, str], str]:
        """Valores do build para as chaves de fonte; exige o componente fonts instalado e íntegro."""
        if "fonts" not in state.components:
            listed = " ".join(f"--component {c}" for c in [*state.components, "fonts"])
            raise InstallError(
                _(
                    "as fontes Inter e JetBrains Mono fazem parte do componente fonts, que não está instalado; "
                    "use `install --mode {mode} {options}`. Nada foi alterado."
                ).format(mode=state.mode, options=listed)
            )
        broken = [
            path
            for path, digest in state.files.items()
            if path.startswith(f"{FONTS_DIR}/")
            and (not self._data(path).is_file() or sha256(self._data(path).read_bytes()) != digest)
        ]
        if broken:
            raise InstallError(
                _("{path}: ausente ou editado; repita `install`. Nada foi alterado.").format(path=self._show(broken[0]))
            )
        parser = self._build_settings(state, state.mode, FONT_SETTINGS)
        values: dict[tuple[str, str], str] = {}
        for group, key in FONT_KEYS:
            value = parser.get(group, key, fallback="")
            if not value or "\n" in value:
                raise InstallError(
                    _("{file}: falta [{group}] {key}; rode `make build`. Nada foi alterado.").format(
                        file=FONT_SETTINGS, group=group, key=key
                    )
                )
            values[(group, key)] = value
        return values

    def _build_settings(self, state: State, mode: str, name: str) -> configparser.ConfigParser:
        """Lê um arquivo de configurações gerado (installer/*.kconfig) do build do tema, num modo."""
        data = self._theme_artifacts(state).files[mode].get(name)
        if data is None:
            raise InstallError(_("build sem {file}; rode `make build`. Nada foi alterado.").format(file=name))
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
            self._say(_("Usar as fontes do tema em todos os aplicativos (kdeglobals):"))
            for (group, key), value in values.items():
                self._say(f"  - [{group}] {key} = {value.split(',', 2)[0]} {value.split(',', 2)[1]} pt")
            if first:
                self._say(_("Os valores atuais ficam registrados; `fonts revert` e `uninstall` voltam a eles."))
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
            self._say(_("Concluído: fontes aplicadas."))
            self._say(
                _(
                    "Aplicativos abertos antes de as fontes serem instaladas só as enxergam ao reabrir; "
                    "os painéis e as barras de título, ao sair e entrar na sessão."
                )
            )
            return 0

    def _revert_fonts(self, previous: dict[str, str | None]) -> None:
        for name in previous:
            group, _sep, key = name.partition("/")
            if (group, key) not in FONT_KEYS:
                raise InstallError(
                    _("registro: chave de fonte inesperada {name!r}; nada foi alterado").format(name=name)
                )
        for name, value in previous.items():
            group, _sep, key = name.partition("/")
            if value is None:
                self.kde.delete("kdeglobals", group, key)
            else:
                self.kde.write("kdeglobals", group, key, value)
        self._notify_fonts()

    def fonts_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.fonts is None:
                raise InstallError(_("as fontes do tema não foram aplicadas por `fonts apply`; nada a desfazer"))
            self._say(_("Voltar às fontes de antes do `fonts apply`:"))
            for name, value in state.fonts.items():
                self._say(f"  - {name}: {value if value is not None else _('padrão do sistema (remover a chave)')}")
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_fonts(state.fonts)
            state.fonts = None
            save_state(self.roots, state)
            self._say(_("Concluído: fontes anteriores restauradas."))
            return 0

    # --- Papel de parede e cursores (etapa 7) ------------------------------------

    def _component_name(self, state: State, component: str, command: str) -> str:
        """Nome da pasta instalada de um componente (o pacote ou o tema), conferido com o registro."""
        if component not in state.components:
            listed = " ".join(f"--component {c}" for c in [*state.components, component])
            raise InstallError(
                _(
                    "`{command}` precisa do componente {component}, que não está instalado; "
                    "use `install --mode {mode} {options}`. Nada foi alterado."
                ).format(command=command, component=component, mode=state.mode, options=listed)
            )
        paths = [path for path in state.files if (owner := component_of(path)) and owner.id == component]
        broken = [
            path
            for path in paths
            if not self._data(path).is_file() or sha256(self._data(path).read_bytes()) != state.files[path]
        ]
        if broken:
            raise InstallError(
                _("{path}: ausente ou editado; repita `install`. Nada foi alterado.").format(path=self._show(broken[0]))
            )
        owner = next(c for c in COMPONENTS if c.id == component)
        names = {package_of(path, owner) for path in paths}
        if len(names) != 1:
            raise InstallError(
                _("componente {component}: esperado um só pacote, há {packages}. Nada foi alterado.").format(
                    component=component, packages=sorted(names)
                )
            )
        return names.pop()

    def _set_wallpapers(self, wallpapers: list[identity.Wallpaper]) -> None:
        output = self.kde.evaluate_script(identity.set_script(wallpapers))
        if identity.WALLPAPER_DONE not in output:
            raise InstallError(
                _("o Plasma não confirmou a troca do papel de parede (saída: {output})").format(
                    output=output.strip() or _("vazia")
                )
            )

    def wallpaper_apply(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            package = self._component_name(state, "wallpaper", "wallpaper apply")
            self._require_tools(("qdbus6", "kreadconfig6", "kwriteconfig6"))
            image = self._package_uri(package)
            first = state.wallpaper is None
            self._say(_("Usar o papel de parede {package}:").format(package=package))
            self._say("  - " + _("em todas as áreas de trabalho (plugin de imagem do Plasma)"))
            self._say("  - " + _("na tela de bloqueio ({file})").format(file=identity.LOCKSCREEN_KEY[0]))
            if first:
                self._say(_("O papel de parede atual fica registrado; `wallpaper revert` e `uninstall` voltam a ele."))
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
            self._say(_("Concluído: papel de parede aplicado."))
            return 0

    def _reachable_wallpaper(self, saved: identity.WallpaperRecord) -> tuple[identity.WallpaperRecord, list[str]]:
        """O registro com o que sumiu da máquina trocado pelo padrão: plugin de imagem e a imagem padrão."""
        notes: list[str] = []
        desktops = []
        for w in saved.desktops:
            if not self.available.wallpaper_plugin(w.plugin):
                notes.append(
                    _("área de trabalho {desktop}: o plugin {plugin} não existe mais; volta à imagem padrão").format(
                        desktop=w.desktop, plugin=w.plugin
                    )
                )
                w = identity.Wallpaper(w.desktop, identity.WALLPAPER_PLUGIN, "")
            elif w.plugin == identity.WALLPAPER_PLUGIN and w.image and not self.available.image(w.image):
                notes.append(
                    _("área de trabalho {desktop}: {image} não existe mais; volta à imagem padrão").format(
                        desktop=w.desktop, image=w.image
                    )
                )
                w = identity.Wallpaper(w.desktop, w.plugin, "")
            desktops.append(w)
        lockscreen = saved.lockscreen
        if lockscreen is not None and not self.available.image(lockscreen):
            notes.append(_("tela de bloqueio: {image} não existe mais; volta à imagem padrão").format(image=lockscreen))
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
            self._say("  - " + _("aviso: {note}").format(note=note))
        for w in saved.desktops:
            image = w.image or _("a padrão do Plasma")
            self._say(
                "  - "
                + _("área de trabalho {desktop}: plugin {plugin}, imagem {image}").format(
                    desktop=w.desktop, plugin=w.plugin, image=image
                )
            )
        lockscreen = saved.lockscreen or _("a padrão do Plasma (remover a chave)")
        self._say("  - " + _("tela de bloqueio: {image}").format(image=lockscreen))

    def wallpaper_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.wallpaper is None:
                raise InstallError(_("`wallpaper apply` não foi usado; nada a desfazer"))
            saved, notes = self._reachable_wallpaper(identity.parse_record(state.wallpaper))
            self._require_tools(("qdbus6", "kwriteconfig6"))
            self._say(_("Voltar ao papel de parede de antes do `wallpaper apply`:"))
            self._say_wallpaper_record(saved, notes)
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_wallpaper(saved)
            state.wallpaper = None
            save_state(self.roots, state)
            self._say(_("Concluído: papel de parede anterior restaurado."))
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
            shown = current or _("{theme}, o padrão").format(theme=identity.CURSOR_DEFAULT)
            self._say(_("Usar os cursores {theme} (atual: {current}).").format(theme=theme, current=shown))
            if first:
                self._say(_("O tema atual fica registrado; `cursors revert` e `uninstall` voltam a ele."))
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
            self._say(_("Concluído: cursores aplicados."))
            self._say(_("Aplicativos X11 e GTK 3 abertos antes trocam o cursor ao reabrir."))
            return 0

    def _cursor_record(self, record: Mapping[str, str | None]) -> str | None:
        if set(record) != {identity.CURSOR_ENTRY}:
            raise InstallError(
                _("registro: chaves inesperadas em `cursors`: {keys}; nada foi alterado").format(keys=sorted(record))
            )
        return record[identity.CURSOR_ENTRY]

    def _cursor_target(self, previous: str | None) -> tuple[str | None, str]:
        """O tema a que o revert volta e um aviso; um tema que sumiu da máquina vira o padrão."""
        if previous is None or self.available.cursor_theme(previous):
            return previous, ""
        return None, _("{theme} não existe mais nesta máquina; volta ao padrão do Plasma").format(theme=previous)

    def _revert_cursors(self, previous: str | None) -> None:
        target, _warning = self._cursor_target(previous)
        if target is not None or self.available.cursor_theme(identity.CURSOR_DEFAULT):
            self._switch_cursor(target or identity.CURSOR_DEFAULT)
        if target is None:
            # Sem a chave, como antes; o padrão do Plasma é o mesmo tema que acabou de ser aplicado.
            self.kde.delete(*identity.CURSOR_KEY)

    def cursors_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.cursors is None:
                raise InstallError(_("`cursors apply` não foi usado; nada a desfazer"))
            previous = self._cursor_record(state.cursors)
            self._require_tools((identity.CURSOR_TOOL, "kreadconfig6", "kwriteconfig6"))
            target, gone = self._cursor_target(previous)
            shown = target or _("{theme} (padrão, remover a chave)").format(theme=identity.CURSOR_DEFAULT)
            self._say(_("Voltar aos cursores {theme}.").format(theme=shown))
            if gone:
                self._say("  - " + _("aviso: {note}").format(note=gone))
            if (code := self._gate(dry_run)) is not None:
                return code
            self._revert_cursors(previous)
            state.cursors = None
            save_state(self.roots, state)
            self._say(_("Concluído: cursores anteriores restaurados."))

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
                    _("{file}: falta [{section}] {key}; rode `make build`. Nada foi alterado.").format(
                        file=settings.build_file, section=f"{file}:{group}", key=key
                    )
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
                self._say(_("Sem o dbus-send, a troca do serviço D-Bus vale a partir da próxima sessão."))

    def _check_settings(self, state: State, settings: SettingsSet) -> None:
        missing = [c for c in settings.components if c not in state.components]
        if missing:
            listed = " ".join(f"--component {c}" for c in [*state.components, *missing])
            raise InstallError(
                _(
                    "`{command}` precisa dos componentes {components}, que não estão instalados; "
                    "use `install --mode {mode} {options}`. Nada foi alterado."
                ).format(
                    command=f"{settings.name} apply", components=", ".join(missing), mode=state.mode, options=listed
                )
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
                    _(
                        "`{command}`: {path} não está instalado ou foi editado; "
                        "repita `install --mode {mode} {options}`. Nada foi alterado."
                    ).format(command=f"{settings.name} apply", path=self._show(path), mode=state.mode, options=listed)
                )
        absent = self.kde.missing_tools(settings.tools)
        if absent:
            raise InstallError(
                _(
                    "`{command}` precisa de {tools} ({source}), que não foi encontrado; {fix}. Nada foi alterado."
                ).format(
                    command=f"{settings.name} apply",
                    tools=", ".join(absent),
                    source=_(settings.tools_source),
                    fix=_(settings.tools_fix),
                )
            )
        if settings.desktop_file and self._desktop_file(settings.desktop_file) is None:
            raise InstallError(
                _("`{command}`: {file} não está em nenhuma pasta applications; {fix}. Nada foi alterado.").format(
                    command=f"{settings.name} apply", file=settings.desktop_file, fix=_(settings.tools_fix)
                )
            )
        if (
            "kvantum" in settings.components
            and self.roots.data.resolve() != (self.roots.home / ".local/share").resolve()
        ):
            # O Kvantum 1.1.9 procura temas em ~/.local/share/themes fixo, sem ler $XDG_DATA_HOME.
            raise InstallError(
                _(
                    "o Kvantum só procura temas em {folder}, e $XDG_DATA_HOME aponta "
                    "para {data}; o tema instalado não seria encontrado. Nada foi alterado."
                ).format(folder=self.roots.home / ".local/share/themes", data=self.roots.data)
            )
        if settings.dbus_service:
            target = self._data(settings.dbus_service)
            if target.exists() and not _our_service(target):
                raise InstallError(
                    _("{path}: existe e não foi criado por este instalador. Nada foi alterado.").format(path=target)
                )

    def _vitral_health(self) -> list[tuple[str, str]]:
        """Com o Vitral aplicado, o programa, o .desktop e o serviço D-Bus ainda existem?

        Sem eles, as pastas, o "mostrar na pasta" e o Meta+E apontam para nada.
        """
        fix = _("reinstale com `make vitral-install` ou volte ao anterior com `vitral revert`")
        problems: list[str] = []
        if self.kde.runner.which(VITRAL.tools[0]) is None:
            problems.append(_("o programa vitral não está no PATH"))
        if self._desktop_file(VITRAL.desktop_file) is None:
            problems.append(_("{file} não está em nenhuma pasta applications").format(file=VITRAL.desktop_file))
        service = self._data(VITRAL.dbus_service)
        if service.is_file() and _our_service(service):
            for line in service.read_text(encoding="utf-8").splitlines():
                program = line.removeprefix("Exec=").split(" ")[0] if line.startswith("Exec=") else ""
                if program and not Path(program).is_file():
                    problems.append(_("o serviço D-Bus inicia {program}, que não existe").format(program=program))
        if not problems:
            return [("ok", _("Vitral aplicado: programa, .desktop e serviço D-Bus presentes"))]
        return [
            ("aviso", _("Vitral aplicado, mas {problem}; {fix}").format(problem=problem, fix=fix))
            for problem in problems
        ]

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
                _("caminho de {tool} inaceitável num serviço D-Bus: {path!r}. Nada foi alterado.").format(
                    tool=settings.tools[0], path=program
                )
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
                raise InstallError(
                    _("{path}: foi trocado por outro arquivo; remova-o à mão se quiser").format(path=target)
                )
            target.unlink()

    def _move_shortcut(self, state: State, settings: SettingsSet) -> None:
        """Passa Meta+E de `shortcut_from` para `shortcut_to`, guardando antes os atalhos dos dois."""
        if not settings.shortcut_to:
            return
        if self.kde.runner.which(SHORTCUT_TOOL) is None:
            self._say(_("Sem o {tool}, o atalho Meta+E ficou como estava.").format(tool=SHORTCUT_TOOL))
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
                _(
                    "o kglobalaccel não aceitou Meta+E para {desktop}: a tecla deve estar em uso por outro "
                    "atalho. O atalho continua como estava; o resto do `{name} apply` foi feito. Libere a "
                    "tecla em Configurações do Sistema > Atalhos e rode o apply de novo, ou desfaça com "
                    "`{name} revert`."
                ).format(desktop=settings.shortcut_to, name=settings.name)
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
            self._say(_(settings.applying))
            for (file, group, key), value in values.items():
                self._say(f"  - {file} [{group}] {key} = {value}")
            if settings.dbus_service:
                self._say(
                    "  - "
                    + _(
                        "criar {path}: o D-Bus inicia o {program} "
                        'para os pedidos de "mostrar na pasta" (org.freedesktop.FileManager1)'
                    ).format(path=self._show(settings.dbus_service), program=settings.tools[0])
                )
            if settings.shortcut_to:
                self._say(
                    "  - "
                    + _(
                        "atalho global Meta+E: inicia {target} em vez de {source} "
                        "(pelo kglobalaccel, como nas Configurações do Sistema)"
                    ).format(target=settings.shortcut_to, source=settings.shortcut_from)
                )
            if first:
                self._say(
                    _("Os valores atuais ficam registrados; `{name} revert` e `uninstall` voltam a eles.").format(
                        name=name
                    )
                )
            elif record != getattr(state, name):
                self._say(
                    _("As chaves novas desde o primeiro `{name} apply` também ficam registradas.").format(name=name)
                )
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
            self._say(_(settings.applied))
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
            raise InstallError(
                _("registro: chave inesperada em `{name}`: {key!r}; nada foi alterado").format(
                    name=settings.name, key=unknown[0]
                )
            )
        shortcuts = {name: _stored_keys(previous[name]) for name in previous if name in settings.shortcut_entries}
        if shortcuts and self.kde.runner.which(SHORTCUT_TOOL) is None:
            raise InstallError(
                _("o {tool} é preciso para devolver o atalho Meta+E; nada foi alterado").format(tool=SHORTCUT_TOOL)
            )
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
                missing.append(
                    _("{value} não existe mais nesta máquina; {key} volta ao padrão do Plasma").format(
                        value=value, key=name
                    )
                )
        return RevertPlan(shortcuts, foreign, values, missing)

    def _say_revert_plan(self, settings: SettingsSet, plan: RevertPlan) -> None:
        for note in plan.missing:
            self._say("  - " + _("aviso: {note}").format(note=note))
        if not settings.dbus_service:
            return
        if plan.foreign_service:
            self._say(
                "  - "
                + _(
                    "{path}: foi trocado por outro arquivo depois do apply; "
                    "fica como está (remova-o à mão se não for seu)"
                ).format(path=self._show(settings.dbus_service))
            )
        else:
            self._say("  - " + _("remover {path}").format(path=self._show(settings.dbus_service)))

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
                raise InstallError(_("`{name} apply` não foi usado; nada a desfazer").format(name=name))
            self._say(_("Voltar ao que havia antes do `{name} apply`:").format(name=name))
            plan = self._revert_plan(settings, previous)
            for key, value in previous.items():
                if key in settings.shortcut_entries:
                    self._say(f"  - {key}: {_describe_keys(value)}")
                else:
                    value = plan.values[key]
                    self._say(f"  - {key}: {value if value is not None else _('padrão do sistema (remover a chave)')}")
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
            self._say(_(settings.reverted))
            return 0

    def layout_dock(self, position: str, *, dry_run: bool = False) -> int:
        script = dock_script(position)
        with self._lock(dry_run):
            state = self._require_state()
            if state.layout is None:
                raise InstallError(_("o layout do Matiz não foi aplicado; use `layout apply` primeiro"))
            self._require_tools(("qdbus6",))
            self._say(_("Mover o dock para {position}.").format(position=_(DOCK_POSITIONS[position])))
            if (code := self._gate(dry_run)) is not None:
                return code
            output = self.kde.evaluate_script(script)
            moved = output.strip().removeprefix("graphite-blue: dock ")
            if not moved.isdigit() or moved == "0":
                raise InstallError(_("dock não encontrado (nenhum painel com a lista de tarefas); nada foi alterado"))
            self._say(_("Concluído: dock {position}.").format(position=_(DOCK_POSITIONS[position])))
            self._say(_("`layout apply` volta à posição definida nos tokens (layout.dock.position)."))
            return 0

    def layout_launcher(self, *, dry_run: bool = False) -> int:
        """Troca o menu de aplicativos da barra pelo lançador do Matiz, no mesmo lugar.

        Para layouts aplicados antes do lançador existir: `layout apply` também o traria, mas
        recriaria a barra e o dock, e com eles a configuração dos widgets (apps fixos, cidade do clima).
        """
        with self._lock(dry_run):
            state = self._require_state()
            if state.layout is None:
                raise InstallError(_("o layout do Matiz não foi aplicado; use `layout apply` primeiro"))
            if not (self.roots.data / "plasma/plasmoids" / LAUNCHER / "metadata.json").is_file():
                raise InstallError(
                    _("o lançador do Matiz não está instalado; rode `install` antes. Nada foi alterado.")
                )
            target = self.roots.locate(LAYOUT_FILES[0])
            found = swap_launcher(target.read_text(encoding="utf-8") if target.is_file() else "")[1]
            if found == 0:
                self._say(_("Nada a trocar: nenhum painel usa o menu de aplicativos padrão."))
                return 0
            self._require_tools(("systemctl",))
            self._say(_("Trocar o menu de aplicativos da barra pelo lançador do Matiz, no mesmo lugar:"))
            self._say("  - " + _("parar o Plasma, trocar o widget e iniciá-lo de novo"))
            self._say("  - " + _("o atalho, o ícone, o texto e os demais widgets ficam como estão"))
            self._say(_("O layout atual vai antes para um novo backup."))
            if (code := self._gate(dry_run)) is not None:
                return code
            with self._shell_stopped():
                # Com o Plasma parado, porque ele grava os painéis ao sair: o backup e a troca leem
                # o arquivo completo.
                before = create_backup(self.roots, list(LAYOUT_FILES), LAUNCHER_REASON)
                state.backups.append(before.id)
                save_state(self.roots, state)
                self._say(_("Backup do layout atual: {id}").format(id=before.id))
                text = target.read_text(encoding="utf-8")
                swapped_text, swapped = swap_launcher(text)
                if swapped:
                    atomic_write(target, swapped_text.encode("utf-8"), mode=target.stat().st_mode & 0o777)
            self._say(
                _("Concluído: lançador do Matiz na barra. Para voltar ao menu anterior: restore {id}").format(
                    id=before.id
                )
            )
            return 0

    def layout_tray(self, *, dry_run: bool = False) -> int:
        """Arruma a barra: bandeja e widgets de status do Matiz, relógio, sino e engrenagem (ADR 0011).

        Para layouts aplicados antes desses widgets existirem: `layout apply` também os traria, mas
        recriaria a barra e o dock, e com eles a configuração dos widgets (apps fixos, cidade do clima).
        """
        with self._lock(dry_run):
            state = self._require_state()
            if state.layout is None:
                raise InstallError(_("o layout do Matiz não foi aplicado; use `layout apply` primeiro"))
            plasmoids = self.roots.data / "plasma/plasmoids"
            needed = (*LEAD_WIDGETS, *STATUS_WIDGETS, TOPCLOCK, NOTIFICATIONS)
            if not all((plasmoids / widget / "metadata.json").is_file() for widget in needed):
                raise InstallError(
                    _("os widgets de status do Matiz não estão instalados; rode `install` antes. Nada foi alterado.")
                )
            target = self.roots.locate(LAYOUT_FILES[0])
            if not target.is_file():
                raise InstallError(
                    _("a configuração dos painéis do Plasma ({path}) não existe; nada foi alterado").format(
                        path=self.roots.display(LAYOUT_FILES[0])
                    )
                )
            plan = plan_tray(target.read_text(encoding="utf-8"))
            if plan.panels == 0:
                self._say(_("Nada a trocar: a barra já está como o Matiz a quer."))
                return 0
            self._require_tools(("systemctl",))
            self._say(_("Arrumar a barra:"))
            self._say("  - " + _("parar o Plasma, ajustar a barra e iniciá-lo de novo"))
            for change in plan.changes:
                self._say("  - " + _(TRAY_CHANGE_TEXTS[change]))
            self._say(_("O layout atual vai antes para um novo backup."))
            if (code := self._gate(dry_run)) is not None:
                return code
            with self._shell_stopped():
                # Com o Plasma parado, porque ele grava os painéis ao sair: o backup e a troca leem
                # o arquivo completo.
                before = create_backup(self.roots, list(LAYOUT_FILES), TRAY_REASON)
                state.backups.append(before.id)
                save_state(self.roots, state)
                self._say(_("Backup do layout atual: {id}").format(id=before.id))
                # O Plasma grava os painéis ao sair: o que mudar é decidido de novo, no arquivo final.
                rebuilt, changed = rebuild_tray(target.read_text(encoding="utf-8"))
                if changed:
                    atomic_write(target, rebuilt.encode("utf-8"), mode=target.stat().st_mode & 0o777)
            if not changed:
                self._say(
                    _("Nada mudou: o Plasma já tinha deixado a barra como o Matiz a quer. Backup: {id}").format(
                        id=before.id
                    )
                )
                return 0
            self._say(_("Concluído: barra arrumada. Para voltar à barra anterior: restore {id}").format(id=before.id))
            return 0

    def layout_revert(self, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = self._require_state()
            if state.layout is None:
                raise InstallError(_("o layout não foi aplicado por este instalador; nada a desfazer"))
            backup = load_backup(self.roots, state.layout)
            entries = self._layout_entries(backup)
            self._require_tools(("systemctl",))
            self._say(
                _("Voltar os painéis e widgets ao backup {id} ({created}):").format(
                    id=backup.id, created=backup.created
                )
            )
            self._say("  - " + _("parar o Plasma, restaurar a configuração dos painéis e iniciá-lo de novo"))
            self._say(_("O layout atual vai antes para um novo backup."))
            if (code := self._gate(dry_run)) is not None:
                return code
            before = create_backup(self.roots, list(LAYOUT_FILES), LAYOUT_UNDONE_REASON.format(id=backup.id))
            self._say(_("Backup do layout atual: {id}").format(id=before.id))
            self._restore_shell_files(backup, entries)
            state.layout = None
            state.backups.append(before.id)
            save_state(self.roots, state)
            self._say(
                _("Concluído: painéis restaurados. Para voltar ao layout desfeito: restore {id}").format(id=before.id)
            )

            return 0

    # --- uninstall ---------------------------------------------------------

    def _revert_steps(self, previous: Previous, active: ActiveNames, ours: NameSets, force: bool) -> list[Step]:
        steps: list[Step] = []
        if active.color_scheme in ours.color_schemes:
            target = previous.color_scheme
            gone: str | None = None  # o anterior, que sumiu da máquina
            if target is not None and target not in ours.color_schemes and not self.available.color_scheme(target):
                # Sumiu da máquina: o de fábrica do Plasma, se existir; senão, como sem anterior.
                gone = target
                target = DEFAULT_COLOR_SCHEME if self.available.color_scheme(DEFAULT_COLOR_SCHEME) else None
            if target is None or target in ours.color_schemes:
                if not force:
                    raise InstallError(
                        _(
                            "não há esquema de cores anterior registrado. Escolha outro em Configurações do Sistema, "
                            "use `restore`, ou repita com --force para remover sem trocar o esquema. Nada foi alterado."
                        )
                    )
            else:
                if gone is None:
                    description = _("aplicar esquema de cores {target}").format(target=target)
                else:
                    description = _("aplicar esquema de cores {target} ({gone} não existe mais nesta máquina)").format(
                        target=target, gone=gone
                    )
                steps.append(Step(description, partial(self.kde.apply_color_scheme, target)))
        if active.desktop_theme in ours.desktop_themes:
            theme = previous.desktop_theme
            vanished: str | None = None  # o anterior, que sumiu da máquina
            if theme not in ours.desktop_themes and not self.available.desktop_theme(theme):
                vanished = theme
            theme = DEFAULT_DESKTOP_THEME if theme in ours.desktop_themes or vanished is not None else theme
            if self.available.desktop_theme(theme):
                if vanished is None:
                    description = _("aplicar tema do Plasma {theme}").format(theme=theme)
                else:
                    description = _("aplicar tema do Plasma {theme} ({gone} não existe mais nesta máquina)").format(
                        theme=theme, gone=vanished
                    )
                steps.append(Step(description, partial(self.kde.apply_desktop_theme, theme)))
            else:
                # Nem o padrão existe: o Plasma usa o próprio, embutido, quando o tema some.
                if vanished is None:
                    description = _("tema do Plasma: nenhum disponível para aplicar; o Plasma usa o embutido")
                else:
                    description = _(
                        "tema do Plasma: nenhum disponível para aplicar ({gone} não existe mais nesta máquina); "
                        "o Plasma usa o embutido"
                    ).format(gone=vanished)
                steps.append(Step(description, _nothing))
        if active.konsole_profile in ours.konsole_profiles:
            profile = previous.konsole_profile
            if profile and not self.available.konsole_profile(profile):
                steps.append(
                    Step(
                        _(
                            "voltar o Konsole ao perfil padrão de fábrica ({profile} não existe mais nesta máquina)"
                        ).format(profile=profile),
                        partial(self.kde.delete, "konsolerc", "Desktop Entry", "DefaultProfile"),
                    )
                )
            elif profile:
                steps.append(
                    Step(
                        _("voltar o perfil padrão do Konsole para {profile}").format(profile=profile),
                        partial(self.kde.write, "konsolerc", "Desktop Entry", "DefaultProfile", profile),
                    )
                )
            else:
                steps.append(
                    Step(
                        _("voltar o Konsole ao perfil padrão de fábrica"),
                        partial(self.kde.delete, "konsolerc", "Desktop Entry", "DefaultProfile"),
                    )
                )
        return steps

    def uninstall(self, *, force: bool = False, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            state = load_state(self.roots)
            if state is None:
                raise InstallError(_("nenhum tema do Matiz está instalado; nada a remover"))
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

            self._say(
                _("Remover {theme} ({mode}): {components}").format(
                    theme=self._theme_name(state), mode=state.mode, components=", ".join(state.components)
                )
            )
            if layout_backup:
                self._say(_("Painéis: voltar ao backup {id} (o Plasma é reiniciado)").format(id=layout_backup.id))
            if state.fonts is not None:
                self._say(_("Fontes: voltar às de antes do `fonts apply`"))
            if wallpaper is not None:
                self._say(_("Papel de parede: voltar ao de antes do `wallpaper apply`"))
                self._say_wallpaper_record(wallpaper, wallpaper_notes)
            if state.cursors is not None:
                cursor_to, gone = self._cursor_target(cursor)
                self._say(_("Cursores: voltar a {theme}").format(theme=cursor_to or identity.CURSOR_DEFAULT))
                if gone:
                    self._say("  - " + _("aviso: {note}").format(note=gone))
            for settings in SETTINGS_SETS.values():
                if settings.name in plans:
                    self._say(
                        _("{label}: voltar ao que havia antes do `{name} apply`").format(
                            label=_(settings.label), name=settings.name
                        )
                    )
                    self._say_revert_plan(settings, plans[settings.name])
            if steps:
                self._say(_("Na sessão do Plasma:"))
                for step in steps:
                    self._say(f"  - {step.description}")
            restored = sum(path in state.replaced for path in remove)
            self._say(
                _("Arquivos: {removed} a remover, {restored} original(is) a devolver").format(
                    removed=len(remove) - restored, restored=restored
                )
            )
            for path in keep:
                self._say(
                    "  - " + _("{path}: editado depois da instalação; será mantido").format(path=self._show(path))
                )
            self._say(_("Os backups são mantidos."))
            if (code := self._gate(dry_run)) is not None:
                return code

            done: list[str] = []
            try:
                if layout_backup:
                    before = create_backup(self.roots, list(LAYOUT_FILES), "antes de remover o layout")
                    self._say(_("Backup do layout atual: {id}").format(id=before.id))
                    self._restore_shell_files(layout_backup, layout_entries)
                    state.layout = None
                    save_state(self.roots, state)
                    done.append(_("painéis"))
                if state.fonts is not None:
                    self._revert_fonts(state.fonts)
                    state.fonts = None
                    save_state(self.roots, state)
                    done.append(_("fontes"))
                if wallpaper is not None:
                    self._revert_wallpaper(wallpaper)
                    state.wallpaper = None
                    save_state(self.roots, state)
                    done.append(_("papel de parede"))
                if state.cursors is not None:
                    self._revert_cursors(cursor)
                    state.cursors = None
                    save_state(self.roots, state)
                    done.append(_("cursores"))
                for settings in SETTINGS_SETS.values():
                    previous = getattr(state, settings.name)
                    if previous is not None:
                        self._revert_settings(settings, previous, plans[settings.name])
                        setattr(state, settings.name, None)
                        save_state(self.roots, state)
                        done.append(_(settings.label))  # sem lower(): substantivos do alemão
            except InstallError as exc:
                undone = ", ".join(done) or _("nada")
                advice = _(
                    "Já desfeito e registrado: {undone}. Nenhum arquivo do tema foi removido; "
                    "resolva o problema e rode `uninstall` de novo para concluir."
                ).format(undone=undone)
                raise InstallError(f"{exc}\n{advice}") from None
            for step in steps:
                self._say(_("Aplicando: {step}").format(step=step.description))
                try:
                    step.run()
                except InstallError as exc:
                    raise InstallError(f"{exc}\n" + _("Nenhum arquivo foi removido.")) from None
            for path in remove:
                self._remove_owned(path, state.replaced, originals)
            self._prune(state.created_dirs)
            remove_state(self.roots)
            self._say(_("Concluído: tema removido. Backups em {folder}.").format(folder=backups_dir(self.roots)))
            return 0

    # --- backup / restore --------------------------------------------------

    def backup(self) -> int:
        with locked(self.roots):
            made = create_backup(self.roots, config_locations(), "backup manual")
        present = sum(entry.present for entry in made.entries)
        self._say(
            _("Backup criado: {id} ({present} de {total} arquivos existem) em {folder}").format(
                id=made.id, present=present, total=len(CONFIG_FILES), folder=made.directory
            )
        )
        return 0

    def show_backups(self) -> int:
        items = list_backups(self.roots)
        if not items:
            self._say(_("Nenhum backup em {folder}.").format(folder=backups_dir(self.roots)))
        for backup_id, item in items:
            if isinstance(item, Backup):
                present = sum(entry.present for entry in item.entries)
                # O motivo (`item.reason`) é o texto gravado no backup: fica como está.
                self._say(
                    _("{id}  {created}  {reason}  ({count} arquivo(s))").format(
                        id=backup_id, created=item.created, reason=item.reason, count=present
                    )
                )
            else:
                self._say(_("{id}  INVÁLIDO: {error}").format(id=backup_id, error=item))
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
                        Step(
                            _("aplicar esquema de cores {target}").format(target=scheme),
                            partial(self.kde.apply_color_scheme, scheme),
                        )
                    )
            if entry.location == Location("config", "plasmarc"):
                theme = (
                    self.kde.read(copy, "Theme", "name", default=DEFAULT_DESKTOP_THEME)
                    if entry.present
                    else DEFAULT_DESKTOP_THEME
                )
                if theme != active.desktop_theme:
                    steps.append(
                        Step(
                            _("aplicar tema do Plasma {theme}").format(theme=theme),
                            partial(self.kde.apply_desktop_theme, theme),
                        )
                    )
        return steps

    def restore(self, backup_id: str | None = None, *, dry_run: bool = False) -> int:
        with self._lock(dry_run):
            if backup_id is None:
                valid = [item for _, item in list_backups(self.roots) if isinstance(item, Backup)]
                if not valid:
                    raise InstallError(_("nenhum backup válido em {folder}").format(folder=backups_dir(self.roots)))
                backup = valid[-1]
            else:
                backup = load_backup(self.roots, backup_id)
            pending = [entry for entry in backup.entries if not current_matches(self.roots, entry)]
            if not pending:
                self._say(_("Nada a restaurar: os arquivos já estão como no backup {id}.").format(id=backup.id))
                return 0
            self._require_tools()
            steps = self._restore_steps(backup, pending)
            shell_files = [entry for entry in pending if entry.location in LAYOUT_FILES]

            self._say(
                _("Restaurar o backup {id} ({created}, {reason}):").format(
                    id=backup.id, created=backup.created, reason=backup.reason
                )
            )
            for entry in pending:
                where = self.roots.display(entry.location)
                action = _("{path}: restaurar") if entry.present else _("{path}: remover (não existia no backup)")
                self._say("  - " + action.format(path=where))
            for step in steps:
                self._say("  - " + _("sessão: {step}").format(step=step.description))
            if shell_files:
                self._say("  - " + _("sessão: parar e iniciar o Plasma para recarregar os painéis"))
            self._say(_("O estado atual desses arquivos vai antes para um novo backup."))
            if (code := self._gate(dry_run)) is not None:
                return code

            before = create_backup(self.roots, [entry.location for entry in pending], f"antes de restaurar {backup.id}")
            self._say(_("Backup do estado atual: {id}").format(id=before.id))
            warnings: list[str] = []
            for step in steps:
                self._say(_("Aplicando: {step}").format(step=step.description))
                try:
                    step.run()
                except InstallError as exc:
                    warnings.append(str(exc))
            for entry in pending:
                if entry not in shell_files:
                    restore_entry(self.roots, backup, entry)
            if shell_files:
                self._restore_shell_files(backup, shell_files)
            self._relink_undone_layout(backup, shell_files)
            for warning in warnings:
                self._say(_("Aviso: {warning}").format(warning=warning))
            self._say(_("Concluído. Para desfazer: restore {id}").format(id=before.id))
            self._say(_("Atalhos e efeitos do KWin podem exigir sair e entrar na sessão."))
            return 0

    def _relink_undone_layout(self, backup: Backup, shell_files: list[Entry]) -> None:
        """Restaurar o backup que `layout revert` fez traz o layout de volta; o registro volta a apontar
        para o ponto de volta de antes do layout, para que `layout revert` e `uninstall` o desfaçam."""
        match = LAYOUT_UNDONE.fullmatch(backup.reason)
        state = load_state(self.roots)
        if match is None or not shell_files or state is None or state.layout is not None:
            return
        original = load_backup(self.roots, match.group("id"))
        state.layout = original.id
        save_state(self.roots, state)
        self._say(_("Layout: aplicado de novo; `layout revert` volta ao backup {id}.").format(id=original.id))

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
            self._say(_("Nenhum tema do Matiz instalado."))
        else:
            # `state.status` é o valor do registro (um código); só a exibição é traduzida.
            self._say(
                _("{theme}: {status}, modo {mode}, {count} arquivo(s); componentes: {components}").format(
                    theme=self._theme_name(state),
                    status=_status_label(state.status),
                    mode=state.mode,
                    count=len(state.files),
                    components=", ".join(state.components),
                )
            )
            if state.status == IN_PROGRESS:
                self._say(_("A última operação foi interrompida: repita `install` para concluir ou use `uninstall`."))
            if state.theme is None:
                self._say(
                    _("Registro de antes dos temas: `install --mode {mode}` troca o tema pelo {theme}.").format(
                        mode=state.mode, theme=DEFAULT_THEME
                    )
                )
            if state.layout:
                self._say(_("Layout: aplicado; `layout revert` volta ao backup {id}.").format(id=state.layout))
            else:
                self._say(_("Layout: não aplicado por este instalador."))
            if state.fonts is not None:
                self._say(
                    _("Fontes: Inter e JetBrains Mono em todos os aplicativos; `fonts revert` volta às anteriores.")
                )
            if state.wallpaper is not None:
                self._say(_("Papel de parede: o do tema; `wallpaper revert` volta ao anterior."))
            if state.cursors is not None:
                self._say(_("Cursores: os do tema; `cursors revert` volta aos anteriores."))
            for settings in SETTINGS_SETS.values():
                if getattr(state, settings.name) is not None:
                    self._say(_(settings.status))
        if not self.kde.missing_tools(("kreadconfig6",)):
            active = self.kde.active()
            default = _("(padrão)")
            self._say(
                _("Aplicado agora: esquema {scheme}, tema do Plasma {theme}, perfil do Konsole {profile}").format(
                    scheme=active.color_scheme or default,
                    theme=active.desktop_theme,
                    profile=active.konsole_profile or default,
                )
            )
        valid = [item for _, item in list_backups(self.roots) if isinstance(item, Backup)]
        if valid:
            self._say(_("Backups: {count} (mais recente: {id})").format(count=len(valid), id=valid[-1].id))
        else:
            self._say(_("Backups: {count}").format(count=len(valid)))
        return 0

    def doctor(self) -> int:
        """Diagnóstico somente leitura. Sai com 1 se algo impede a instalação."""
        results: list[tuple[str, str]] = []
        desktop = self.env.get("XDG_CURRENT_DESKTOP", "")
        session = self.env.get("XDG_SESSION_TYPE", "")
        desktop_level = "ok" if "KDE" in desktop.split(":") else "aviso"
        results.append((desktop_level, _("desktop: {desktop}").format(desktop=desktop or _("desconhecido"))))
        session_level = "ok" if session in {"wayland", "x11"} else "aviso"
        results.append((session_level, _("sessão: {session}").format(session=session or _("desconhecida"))))
        if self.kde.runner.which("plasmashell"):
            version = self.kde.runner.run(["plasmashell", "--version"]).stdout.strip().rpartition(" ")[2]
            shown = version or _("desconhecido")
            if version == VERIFIED_PLASMA:
                results.append(("ok", _("Plasma {version}").format(version=shown)))
            else:
                text = _("Plasma {version} (verificado só no {verified})").format(
                    version=shown, verified=VERIFIED_PLASMA
                )
                results.append(("aviso", text))
        else:
            results.append(("erro", _("plasmashell não encontrado")))
        for tool in REQUIRED_TOOLS:
            found = self.kde.runner.which(tool)
            results.append(("ok" if found else "erro", f"{tool}: {found or _('ausente')}"))
        try:
            themes = build_themes(self.build_dir)
            for info in themes:
                artifacts = load_artifacts(self.build_dir, info.slug)
                names = ", ".join(f"{mode}: {artifacts.names[mode].color_scheme}" for mode in MODES)
                results.append(("ok", _("build verificado: {theme} ({names})").format(theme=info.name, names=names)))
        except InstallError as exc:
            results.append(("erro", str(exc)))
        for location in config_locations():
            try:
                self.roots.locate(location)
            except InstallError as exc:
                results.append(("erro", _("{error} (o backup não pode copiá-lo)").format(error=exc)))
        try:
            state = load_state(self.roots)
            if state is None:
                results.append(("ok", _("instalação: nenhuma registrada")))
            else:
                level = "aviso" if state.status == IN_PROGRESS else "ok"
                results.append(
                    (
                        level,
                        _("instalação: {status}, modo {mode}").format(
                            status=_status_label(state.status), mode=state.mode
                        ),
                    )
                )
                if state.vitral is not None:
                    results += self._vitral_health()
        except InstallError as exc:
            results.append(("erro", str(exc)))
        invalid = [backup_id for backup_id, item in list_backups(self.roots) if not isinstance(item, Backup)]
        if invalid:
            results.append(("aviso", _("backups inválidos: {ids}").format(ids=", ".join(invalid))))
        if self.kde.runner.which("qdbus6"):
            blur = self.kde.runner.run(
                ["qdbus6", "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.isEffectLoaded", "blur"]
            )
            if blur.returncode == 0 and blur.stdout.strip() == "true":
                results.append(("ok", _("blur do KWin ativo")))
            elif blur.returncode == 0:
                results.append(("aviso", _("blur do KWin desligado: no modo Glass o Plasma usa as variantes opacas")))
            else:
                results.append(("info", _("blur do KWin: não foi possível consultar")))
        if self.kde.runner.which("systemctl"):
            if self.kde.shell_running():
                results.append(
                    (
                        "ok",
                        _("plasmashell como serviço ({service}): layout pode ser desfeito").format(
                            service=SHELL_SERVICE
                        ),
                    )
                )
            else:
                results.append(
                    ("aviso", _("{service} inativo: `layout` fica indisponível").format(service=SHELL_SERVICE))
                )
        else:
            results.append(("aviso", _("systemctl ausente: `layout` fica indisponível")))
        for level, text in results:
            self._say(f"[{_(DOCTOR_LEVELS[level])}] {text}")

        return 1 if any(level == "erro" for level, _ in results) else 0


# O que `status` e `doctor` mostram para cada valor de `State.status` (o valor gravado não muda).
STATUS_LABELS = {INSTALLED: N_("instalado"), IN_PROGRESS: N_("em andamento")}


def _status_label(status: str) -> str:
    return _(STATUS_LABELS[status]) if status in STATUS_LABELS else status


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
