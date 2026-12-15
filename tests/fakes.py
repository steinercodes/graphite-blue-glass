"""KDE simulado para os testes do instalador.

Reproduz o comportamento observável das ferramentas reais sobre arquivos de um
HOME temporário: kreadconfig6/kwriteconfig6 leem e gravam INI simples, e as
ferramentas `plasma-apply-*` recusam nomes indisponíveis e ignoram nomes já
aplicados, como as reais (ver `plasma-apply-colorscheme --help`).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from gbg_install.kde import CommandResult
from gbg_install.paths import Roots

TOOLS = {
    "kreadconfig6",
    "kwriteconfig6",
    "plasma-apply-colorscheme",
    "plasma-apply-desktoptheme",
    "plasmashell",
    "qdbus6",
}
SYSTEM_SCHEMES = {"BreezeDark", "BreezeLight"}
SYSTEM_THEMES = {"default", "breeze-dark"}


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
        self.calls.append(call)
        command = call[0]
        if command not in self.tools:
            raise AssertionError(f"ferramenta ausente chamada: {command}")
        if command in self.failing:
            return CommandResult(1, "", "falha simulada")

        def option(name: str) -> str:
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
        if command == "plasmashell":
            return CommandResult(0, "plasmashell 6.8.4\n", "")
        if command == "qdbus6":
            return CommandResult(0, f"{self.blur}\n", "")
        raise AssertionError(f"comando inesperado: {call}")

    def _apply(self, name: str, available: bool, file: str, group: str, key: str) -> CommandResult:
        if not available:
            return CommandResult(1, "", f"{name} não encontrado")
        default = "default" if file == "plasmarc" else None
        if (self.value(file, group, key) or default) == name:
            return CommandResult(0, f"{name} já está definido\n", "")
        self._set(file, group, key, name)
        return CommandResult(0, "", "")
