"""O que ainda existe na máquina, antes de voltar a um valor anterior (revert e uninstall).

Um tema, um cursor ou uma imagem registrados no `apply` podem ter sido removidos depois (pacote
desinstalado, arquivo apagado). Voltar a eles faria as ferramentas do Plasma recusarem o nome e o
`revert` parar no meio, ou deixaria o Plasma com uma imagem que não existe. O instalador consulta
esta classe e, para o que sumiu, volta ao padrão do Plasma e diz isso no plano.

Procura nas mesmas pastas que o KDE: `$XDG_DATA_HOME` e `$XDG_DATA_DIRS` (padrão
`/usr/local/share:/usr/share`), mais `~/.icons` para cursores e ícones e `$XDG_CONFIG_HOME/Kvantum`.
Só lê o sistema de arquivos; nada é executado.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from matiz_install.paths import Roots

DEFAULT_DATA_DIRS = "/usr/local/share:/usr/share"


def _plain_name(name: str) -> bool:
    """Nome de tema que vira uma pasta: sem barra, sem `..`, sem caracteres de controle."""
    return bool(name) and "/" not in name and name not in {".", ".."} and all(ch >= " " for ch in name)


@dataclass(frozen=True)
class Available:
    data_dirs: tuple[Path, ...]
    icon_dirs: tuple[Path, ...]
    cursor_dirs: tuple[Path, ...]
    config: Path

    @classmethod
    def from_env(cls, roots: Roots, env: Mapping[str, str]) -> Available:
        system = [Path(p) for p in (env.get("XDG_DATA_DIRS") or DEFAULT_DATA_DIRS).split(":") if p]
        # A especificação XDG manda ignorar caminhos relativos.
        data = (roots.data, *(p for p in system if p.is_absolute()))
        icons = (roots.home / ".icons", *(d / "icons" for d in data))
        # O plasma-apply-cursortheme 6.8.4 só aceita do usuário os temas de ~/.icons, não os de
        # $XDG_DATA_HOME/icons (verificado num HOME temporário, ADR 0015).
        cursors = (roots.home / ".icons", *(d / "icons" for d in data[1:]))
        return cls(data, icons, cursors, roots.config)

    def _in_data(self, *parts: str) -> bool:
        return any(d.joinpath(*parts).exists() for d in self.data_dirs)

    def color_scheme(self, name: str) -> bool:
        return _plain_name(name) and self._in_data("color-schemes", f"{name}.colors")

    def desktop_theme(self, name: str) -> bool:
        """Como o plasma-apply-desktoptheme: a pasta do tema com os metadados."""
        if not _plain_name(name):
            return False
        theme = ("plasma", "desktoptheme", name)
        return self._in_data(*theme, "metadata.json") or self._in_data(*theme, "metadata.desktop")

    def konsole_profile(self, name: str) -> bool:
        return _plain_name(name) and self._in_data("konsole", name)

    def cursor_theme(self, name: str) -> bool:
        """Como o plasma-apply-cursortheme: um tema XCursor, com cursors/left_ptr."""
        return _plain_name(name) and any((d / name / "cursors" / "left_ptr").exists() for d in self.cursor_dirs)

    def icon_theme(self, name: str) -> bool:
        return _plain_name(name) and any((d / name / "index.theme").is_file() for d in self.icon_dirs)

    def kvantum_theme(self, name: str) -> bool:
        if not _plain_name(name):
            return False
        return (self.config / "Kvantum" / name).is_dir() or self._in_data("Kvantum", name)

    def splash_theme(self, name: str) -> bool:
        """Pacote de tema global com tela de abertura. "None" é a escolha "sem tela de abertura"."""
        if name == "None":
            return True
        return _plain_name(name) and self._in_data("plasma", "look-and-feel", name, "contents", "splash")

    def wallpaper_plugin(self, name: str) -> bool:
        return _plain_name(name) and self._in_data("plasma", "wallpapers", name)

    def image(self, uri: str) -> bool:
        """Imagem ou pacote de papel de parede. Só `file:` é conferido; outro esquema fica como está."""
        parts = urlsplit(uri)
        if parts.scheme not in {"", "file"}:
            return True
        path = Path(unquote(parts.path))
        return path.is_absolute() and path.exists()

    def check(self, kind: str, value: str) -> bool:
        """Por nome do tipo, para os conjuntos de configurações (`SettingsSet.availability`)."""
        checks = {
            "color-scheme": self.color_scheme,
            "desktop-theme": self.desktop_theme,
            "icon-theme": self.icon_theme,
            "kvantum-theme": self.kvantum_theme,
            "splash-theme": self.splash_theme,
        }
        return checks[kind](value)
