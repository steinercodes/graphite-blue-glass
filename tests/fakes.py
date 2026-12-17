"""KDE simulado para os testes do instalador.

Reproduz o comportamento observável das ferramentas reais sobre arquivos de um
HOME temporário: kreadconfig6/kwriteconfig6 leem e gravam INI simples, e as
ferramentas `plasma-apply-*` recusam nomes indisponíveis e ignoram nomes já
aplicados, como as reais (ver `plasma-apply-colorscheme --help`).

O plasmashell simulado guarda os painéis em memória, como o real: um script de
layout muda a memória e o arquivo; ao parar, ele grava a memória no arquivo; ao
iniciar, relê o arquivo. Restaurar o arquivo com o shell rodando não adianta.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from matiz_install.kde import CommandResult
from matiz_install.paths import Roots

TOOLS = {
    "kreadconfig6",
    "kwriteconfig6",
    "plasma-apply-colorscheme",
    "plasma-apply-desktoptheme",
    "plasma-apply-cursortheme",
    "plasmashell",
    "qdbus6",
    "systemctl",
    "fc-cache",
    "dbus-send",
    "busctl",
}
META_E = [0x10000000 | 0x45, 0, 0, 0]
APPLETSRC = "plasma-org.kde.plasma.desktop-appletsrc"
LAYOUT_MARKER = "graphite-blue: layout aplicado"
LAYOUT_CLEARED = "graphite-blue: área de trabalho limpa"
LAYOUT_CLEAR_ONLY = "var gbgClearOnly = true;\n"
SYSTEM_SCHEMES = {"BreezeDark", "BreezeLight"}
SYSTEM_THEMES = {"default", "breeze-dark"}
SYSTEM_CURSORS = {"breeze_cursors", "Breeze_Light"}
WALLPAPER_MARK = "graphite-blue: papel de parede "
WALLPAPER_SET = "var gbgWallpapers = "


def read_ini(path: Path) -> dict[str, dict[str, str]]:
    groups: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    if not path.exists():
        return groups
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("[") and line.endswith("]"):
            current = groups.setdefault(line[1:-1], {})
        elif "=" in line and current is not None and not line.startswith("#"):
            key, _, value = line.partition("=")
            current[key] = value
    return groups


def write_ini(path: Path, groups: dict[str, dict[str, str]]) -> None:
    text = "\n".join(
        f"[{name}]\n" + "".join(f"{k}={v}\n" for k, v in values.items()) for name, values in groups.items() if values
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class FakeRunner:
    def __init__(self, roots: Roots) -> None:
        self.roots = roots
        self.tools = set(TOOLS)
        self.calls: list[list[str]] = []
        self.failing: set[str] = set()
        self.blur = "true"
        self.shell = True
        self.font_caches: list[str] = []
        self.signals: list[list[str]] = []
        self.kwin_reconfigured = 0
        self.locked = False
        self.scripts: list[str] = []
        self.script_output: str | None = None
        self._memory: str | None = None
        # kglobalaccel: atalhos de iniciar por .desktop. O do Dolphin vem do X-KDE-Shortcuts dele.
        self.shortcuts: dict[str, list[list[int]]] = {"org.kde.dolphin.desktop": [list(META_E)]}
        self.registered: set[str] = {"org.kde.dolphin.desktop"}
        self.ignored_shortcuts: set[str] = set()  # ações cuja troca o kglobalaccel ignora
        # Áreas de trabalho do plasmashell: id -> plugin e imagem do plugin de imagem.
        self.desktops: dict[int, dict[str, str]] = {
            1: {"plugin": "org.kde.image", "image": "file:///usr/share/wallpapers/Next/"},
            7: {"plugin": "org.kde.color", "image": ""},
        }

    def which(self, name: str) -> str | None:
        return f"/usr/bin/{name}" if name in self.tools else None

    @property
    def applied(self) -> list[list[str]]:
        """Chamadas que alteram a sessão (aplicar temas e gravar configurações)."""
        return [call for call in self.calls if call[0] != "kreadconfig6"]

    def _config(self, name: str) -> Path:
        return Path(name) if Path(name).is_absolute() else self.roots.config / name

    def value(self, file: str, group: str, key: str) -> str | None:
        return read_ini(self._config(file)).get(group, {}).get(key)

    def _set(self, file: str, group: str, key: str, value: str | None) -> None:
        path = self._config(file)
        groups = read_ini(path)
        if value is None:
            groups.get(group, {}).pop(key, None)
        else:
            groups.setdefault(group, {})[key] = value
        write_ini(path, groups)

    def run(self, args: Sequence[str]) -> CommandResult:
        call = list(args)
        if not all(isinstance(arg, str) for arg in call):
            raise TypeError(f"argumento que não é texto (o subprocess real recusaria): {call}")
        self.calls.append(call)
        command = call[0]
        if command not in self.tools:
            raise AssertionError(f"ferramenta ausente chamada: {command}")
        if command in self.failing:
            return CommandResult(1, "", "falha simulada")

        def option(name: str) -> str:
            if name == "--group":  # grupos aninhados: um `--group` por nível, gravados como "A][B"
                return "][".join(call[i + 1] for i, arg in enumerate(call[:-1]) if arg == "--group")
            return call[call.index(name) + 1]

        if command == "kreadconfig6":
            value = self.value(option("--file"), option("--group"), option("--key"))
            default = option("--default") if "--default" in call else ""
            return CommandResult(0, (value if value is not None else default) + "\n", "")
        if command == "kwriteconfig6":
            value = None if "--delete" in call else call[call.index("--") + 1]
            self._set(option("--file"), option("--group"), option("--key"), value)
            return CommandResult(0, "", "")
        if command == "plasma-apply-colorscheme":
            name = call[1]
            available = name in SYSTEM_SCHEMES or (self.roots.data / "color-schemes" / f"{name}.colors").is_file()
            return self._apply(name, available, "kdeglobals", "General", "ColorScheme")
        if command == "plasma-apply-desktoptheme":
            name = call[1]
            available = (
                name in SYSTEM_THEMES or (self.roots.data / "plasma/desktoptheme" / name / "metadata.json").is_file()
            )
            return self._apply(name, available, "plasmarc", "Theme", "name")
        if command == "plasma-apply-cursortheme":
            # O real (6.8.4) só lista temas com cursors/left_ptr (XCursor), e do usuário só em ~/.icons:
            # um tema em $XDG_DATA_HOME/icons não aparece (verificado num HOME temporário, ADR 0015).
            name = call[1]
            available = name in SYSTEM_CURSORS or (self.roots.home / ".icons" / name / "cursors/left_ptr").is_file()
            return self._apply(name, available, "kcminputrc", "Mouse", "cursorTheme")
        if command == "plasmashell":
            return CommandResult(0, "plasmashell 6.8.4\n", "")
        if command == "qdbus6" and call[-2:] == ["org.kde.kwin.Effects.isEffectLoaded", "blur"]:
            return CommandResult(0, f"{self.blur}\n", "")
        if command == "qdbus6" and call[-2] == "org.kde.PlasmaShell.evaluateScript":
            return self._evaluate(call[-1])
        if command == "dbus-send":
            self.signals.append(call[3:])
            return CommandResult(0, "", "")
        if command == "qdbus6" and call[-1] == "org.kde.KWin.reconfigure":
            self.kwin_reconfigured += 1
            return CommandResult(0, "", "")
        if command == "fc-cache":
            self.font_caches.append(call[-1])
            return CommandResult(0, "", "")
        if command == "systemctl":
            return self._systemctl(call[1:])
        if command == "busctl":
            return self._kglobalaccel(call)
        raise AssertionError(f"comando inesperado: {call}")

    # --- kglobalaccel ------------------------------------------------------

    def _kglobalaccel(self, call: list[str]) -> CommandResult:
        start = call.index("call")
        if call[start + 1 : start + 4] != ["org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel"]:
            raise AssertionError(f"busctl inesperado: {call}")
        # Como o busctl real: a assinatura inteira num argumento, e os valores precisam fechar com ela.
        method, signature, count, desktop, action = call[start + 4 : start + 9]
        expected = "asa(ai)" if method == "setForeignShortcutKeys" else "as"
        if signature != expected:
            return CommandResult(1, "", "Too many parameters for signature.")
        if count != "4" or action != "_launch":
            raise AssertionError(f"identificador de ação inesperado: {call}")
        if method != "setForeignShortcutKeys" and len(call) != start + 11:
            return CommandResult(1, "", "Too many parameters for signature.")
        if method == "shortcutKeys":
            if "--json=short" not in call:
                raise AssertionError("shortcutKeys sem --json=short: a saída de texto do busctl não é lida")
            structs = [[seq] for seq in self.shortcuts.get(desktop, [])]
            return CommandResult(0, json.dumps({"type": "a(ai)", "data": [structs]}) + "\n", "")
        if method == "doRegister":
            self.registered.add(desktop)
            return CommandResult(0, "", "")
        if method == "setForeignShortcutKeys":
            if desktop not in self.registered or desktop in self.ignored_shortcuts:
                return CommandResult(0, "", "")  # o real ignora uma ação não registrada
            values = [int(v) for v in call[start + 11 :]]
            keys: list[list[int]] = []
            position = 1
            for _ in range(values[0]):
                size = values[position]
                keys.append(values[position + 1 : position + 1 + size])
                position += 1 + size
            if position != len(values):
                raise AssertionError(f"argumentos a mais ou a menos: {call}")
            # O real recusa uma tecla em uso por outro aplicativo.
            taken = {tuple(seq) for other, seqs in self.shortcuts.items() if other != desktop for seq in seqs}
            self.shortcuts[desktop] = [seq for seq in keys if tuple(seq) not in taken]
            return CommandResult(0, "", "")
        raise AssertionError(f"método inesperado do kglobalaccel: {method}")

    # --- plasmashell -------------------------------------------------------

    @property
    def panels_file(self) -> Path:
        return self.roots.config / APPLETSRC

    def panels(self) -> str | None:
        """Os painéis que o usuário vê: a memória do shell, ou o arquivo se o shell ainda não mudou nada."""
        if self._memory is not None:
            return self._memory
        return self.panels_file.read_text(encoding="utf-8") if self.panels_file.exists() else None

    def set_panels(self, text: str) -> None:
        """Painéis que o shell tem na memória (e grava no arquivo ao parar)."""
        self._remember(text)

    def hold_panels(self, text: str) -> None:
        """O que o plasmashell guarda na memória e grava ao parar, sem mudar o arquivo agora."""
        self._memory = text

    def _remember(self, text: str) -> None:
        self._memory = text
        self.panels_file.parent.mkdir(parents=True, exist_ok=True)
        self.panels_file.write_text(text, encoding="utf-8")

    def _evaluate(self, script: str) -> CommandResult:
        if not self.shell:
            return CommandResult(1, "", "org.kde.plasmashell: serviço não encontrado")
        self.scripts.append(script)
        if self.script_output is not None:
            return CommandResult(0, self.script_output, "")
        if script.startswith(WALLPAPER_SET):
            changes = json.loads(script.splitlines()[0].removeprefix(WALLPAPER_SET).removesuffix(";"))
            done = 0
            for change in changes:
                if change["id"] in self.desktops:
                    self.desktops[change["id"]] = {"plugin": change["plugin"], "image": change["image"]}
                    done += 1
            return CommandResult(0, f"{WALLPAPER_MARK}trocado {done}\n", "")
        if WALLPAPER_MARK in script:
            lines = [
                WALLPAPER_MARK + json.dumps({"id": desktop, **values}) + "\n"
                for desktop, values in sorted(self.desktops.items())
            ]
            return CommandResult(0, "".join(lines), "")
        if LAYOUT_MARKER in script:
            if self.locked:
                return CommandResult(0, "graphite-blue: erro: os widgets do Plasma estão bloqueados\n", "")
            if script.startswith(LAYOUT_CLEAR_ONLY):
                return CommandResult(0, f"{LAYOUT_CLEARED}\n", "")
            self._remember("[Containments][1]\nplugin=graphite-blue-topbar\n\n[Containments][2]\nlocation=bottom\n")
            return CommandResult(0, f"{LAYOUT_MARKER}\n", "")
        if "graphite-blue: dock" in script:
            current = self.panels() or ""
            if "graphite-blue-topbar" not in current:
                return CommandResult(0, "graphite-blue: dock 0\n", "")
            position = script.split('panel.location = "', 1)[1].split('"', 1)[0]
            lines = [f"location={position}" if line.startswith("location=") else line for line in current.splitlines()]
            self._remember("\n".join(lines) + "\n")
            return CommandResult(0, "graphite-blue: dock 1\n", "")
        raise AssertionError(f"script inesperado: {script[:80]}")

    def _systemctl(self, args: list[str]) -> CommandResult:
        if args[:2] == ["--user", "is-active"]:
            return CommandResult(0 if self.shell else 3, "", "")
        if args[:2] == ["--user", "stop"]:
            if self.shell and self._memory is not None:
                self.panels_file.write_text(self._memory, encoding="utf-8")
            self.shell = False
            return CommandResult(0, "", "")
        if args[:2] == ["--user", "start"]:
            self.shell = True
            self._memory = None
            return CommandResult(0, "", "")
        raise AssertionError(f"systemctl inesperado: {args}")

    def _apply(self, name: str, available: bool, file: str, group: str, key: str) -> CommandResult:
        if not available:
            return CommandResult(1, "", f"{name} não encontrado")
        default = {"plasmarc": "default", "kcminputrc": "breeze_cursors"}.get(file)
        if (self.value(file, group, key) or default) == name:
            return CommandResult(0, f"{name} já está definido\n", "")
        self._set(file, group, key, name)
        return CommandResult(0, "", "")
