"""Papel de parede e cursores (etapa 7): scripts do Plasma e o formato do registro.

O papel de parede de cada área de trabalho mora na configuração do plasmashell, que ele
mantém em memória; por isso é lido e trocado pela API de scripts do Plasma (a mesma que o
`plasma-apply-wallpaperimage` usa), nunca editando o arquivo. O registro guarda, por área de
trabalho, o plugin e a imagem de antes; o revert devolve os dois.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from matiz.i18n import _
from matiz_install.errors import InstallError

WALLPAPER_PLUGIN = "org.kde.image"
WALLPAPER_MARK = "graphite-blue: papel de parede "
WALLPAPER_DONE = WALLPAPER_MARK + "trocado "
# Tela de bloqueio: a imagem do plugin de imagem (o padrão do Plasma 6.8.4 na tela de bloqueio).
LOCKSCREEN_KEY = ("kscreenlockerrc", "Greeter][Wallpaper][org.kde.image][General", "Image")
LOCKSCREEN_ENTRY = "/".join(LOCKSCREEN_KEY)
# Cursores: o padrão do Plasma 6.8.4 quando a chave não existe (CursorThemeSettings).
CURSOR_KEY = ("kcminputrc", "Mouse", "cursorTheme")
CURSOR_ENTRY = "/".join(CURSOR_KEY)
CURSOR_DEFAULT = "breeze_cursors"
CURSOR_TOOL = "plasma-apply-cursortheme"
_DESKTOP_ENTRY = re.compile(r"desktop/(\d+)/(plugin|image)")
_PLUGIN = re.compile(r"[A-Za-z0-9_.-]+")


@dataclass(frozen=True)
class Wallpaper:
    """Papel de parede de uma área de trabalho (containment do plasmashell)."""

    desktop: int
    plugin: str
    image: str  # imagem do plugin de imagem; "" = a padrão do Plasma


def read_script() -> str:
    """Imprime, para cada área de trabalho, o id, o plugin e a imagem do plugin de imagem."""
    return (
        "desktops().forEach(function (d) {\n"
        f'    d.currentConfigGroup = ["Wallpaper", {json.dumps(WALLPAPER_PLUGIN)}, "General"];\n'
        f"    print({json.dumps(WALLPAPER_MARK)} + JSON.stringify("
        '{id: d.id, plugin: d.wallpaperPlugin, image: d.readConfig("Image", "")}));\n'
        "});\n"
    )


def set_script(wallpapers: list[Wallpaper]) -> str:
    """Troca plugin e imagem das áreas de trabalho listadas; imprime quantas trocou.

    Os dados vão como JSON numa variável, não colados no código.
    """
    data = [{"id": w.desktop, "plugin": w.plugin, "image": w.image} for w in wallpapers]
    return (
        f"var gbgWallpapers = {json.dumps(data, ensure_ascii=False)};\n"
        "var done = 0;\n"
        "gbgWallpapers.forEach(function (w) {\n"
        "    var d = desktopById(w.id);\n"
        "    if (!d) {\n"
        "        return;\n"
        "    }\n"
        "    d.wallpaperPlugin = w.plugin;\n"
        f'    d.currentConfigGroup = ["Wallpaper", {json.dumps(WALLPAPER_PLUGIN)}, "General"];\n'
        '    d.writeConfig("Image", w.image);\n'
        "    done += 1;\n"
        "});\n"
        f"print({json.dumps(WALLPAPER_DONE)} + done);\n"
    )


def parse_read(output: str) -> list[Wallpaper]:
    """As linhas do `read_script`; recusa saída inesperada em vez de adivinhar."""
    result: list[Wallpaper] = []
    for line in output.splitlines():
        if not line.startswith(WALLPAPER_MARK):
            continue
        try:
            item = json.loads(line.removeprefix(WALLPAPER_MARK))
        except json.JSONDecodeError:
            item = None
        if (
            not isinstance(item, dict)
            or type(item.get("id")) is not int
            or not isinstance(item.get("plugin"), str)
            or not _PLUGIN.fullmatch(item["plugin"])
            or not isinstance(item.get("image"), str)
        ):
            raise InstallError(
                _("papel de parede: resposta inesperada do Plasma: {line!r}; nada foi alterado").format(line=line)
            )
        result.append(Wallpaper(item["id"], item["plugin"], item["image"]))
    if not result:
        raise InstallError(
            _(
                "papel de parede: o Plasma não listou nenhuma área de trabalho (saída: {output}); nada foi alterado"
            ).format(output=output.strip() or _("vazia"))
        )
    return result


def record_entries(wallpapers: list[Wallpaper]) -> dict[str, str | None]:
    """Entradas do registro para estas áreas de trabalho (imagem vazia vira None: a padrão)."""
    entries: dict[str, str | None] = {}
    for w in wallpapers:
        entries[f"desktop/{w.desktop}/plugin"] = w.plugin
        entries[f"desktop/{w.desktop}/image"] = w.image or None
    return entries


@dataclass(frozen=True)
class WallpaperRecord:
    desktops: list[Wallpaper]
    lockscreen: str | None


def parse_record(record: dict[str, str | None]) -> WallpaperRecord:
    """Valida o registro de `wallpaper apply` antes de qualquer mudança (revert e uninstall)."""
    plugins: dict[int, str] = {}
    images: dict[int, str | None] = {}
    for name, value in record.items():
        if name == LOCKSCREEN_ENTRY:
            continue
        match = _DESKTOP_ENTRY.fullmatch(name)
        if match is None:
            raise InstallError(
                _("registro: chave inesperada em `wallpaper`: {key!r}; nada foi alterado").format(key=name)
            )
        desktop = int(match.group(1))
        if match.group(2) == "plugin":
            if value is None or not _PLUGIN.fullmatch(value):
                raise InstallError(_("registro: plugin inválido em {key!r}; nada foi alterado").format(key=name))
            plugins[desktop] = value
        else:
            images[desktop] = value
    if set(plugins) != set(images):
        raise InstallError(_("registro: área de trabalho sem plugin ou sem imagem em `wallpaper`; nada foi alterado"))
    desktops = [Wallpaper(d, plugins[d], images[d] or "") for d in sorted(plugins)]
    return WallpaperRecord(desktops, record.get(LOCKSCREEN_ENTRY))
