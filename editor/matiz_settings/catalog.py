"""Os módulos das Configurações do Sistema do KDE, por categoria (ADR 0020).

Os dados vêm de onde as próprias Configurações do Sistema os leem: os metadados de cada plugin
(`plasma/kcms/systemsettings*`) e as categorias em `/usr/share/systemsettings/categories`. Nada
aqui depende do Qt: o app passa um leitor de metadados (`QPluginLoader`), e os testes, dados
falsos.
"""

from __future__ import annotations

import configparser
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Pastas de plugins e o tipo de cada uma: os em QML abrem dentro do app; os em Qt Widgets, na
# janela do KDE (`kcmshell6`), que um item QML não consegue hospedar.
PLUGIN_DIRS = (("plasma/kcms/systemsettings", "qml"), ("plasma/kcms/systemsettings_qwidgets", "widgets"))
CATEGORY_DIR = Path("/usr/share/systemsettings/categories")
# A página inicial das Configurações do Sistema: o seletor de tema dela trocaria o tema global
# (e desfaria parte do Matiz); as páginas do Matiz fazem esse papel.
EXCLUDED = frozenset({"kcm_landingpage"})
# Símbolo de cada categoria de cima (src/settings/glyphs.toml e src/icons/places.toml).
CATEGORY_GLYPHS = {
    "input-devices": "keyboard",
    "hardware": "plug",
    "network": "network",
    "appearance": "appearance",
    "applications": "window",
    "workspace": "desktop",
    "personalization": "sliders",
    "security-privacy": "shield",
    "regionalsettings": "language",
    "system-administration": "chip",
}
DEFAULT_GLYPH = "settings"

MetadataReader = Callable[[Path], Mapping[str, Any] | None]


@dataclass(frozen=True)
class Category:
    id: str
    name: str
    parent: str
    weight: int


@dataclass(frozen=True)
class Module:
    id: str
    # Caminho do plugin a partir da pasta de plugins do Qt, como o `KcmHost` o recebe.
    path: str
    kind: str
    name: str
    description: str
    icon: str
    category: str
    keywords: tuple[str, ...]
    weight: int


def languages(env: Mapping[str, str]) -> list[str]:
    """Idiomas para os textos dos metadados, do mais preferido ao menos ("pt_BR", "pt")."""
    raw = env.get("LANGUAGE") or env.get("LC_ALL") or env.get("LC_MESSAGES") or env.get("LANG") or ""
    result: list[str] = []
    for item in raw.split(":"):
        code = item.split(".")[0].split("@")[0]
        if not code or code in {"C", "POSIX"}:
            continue
        for candidate in (code, code.split("_")[0]):
            if candidate not in result:
                result.append(candidate)
    return result


def localized(data: Mapping[str, Any], key: str, langs: Sequence[str]) -> str:
    """O texto de `key` no primeiro idioma que tiver, ou o sem idioma (inglês)."""
    for lang in langs:
        value = data.get(f"{key}[{lang}]")
        if isinstance(value, str) and value:
            return value
    value = data.get(key)
    return value if isinstance(value, str) else ""


def _number(value: object, fallback: int) -> int:
    if isinstance(value, bool):
        return fallback
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value)
    return fallback


def parse_category(text: str, langs: Sequence[str]) -> Category | None:
    """Uma categoria de `systemsettings/categories/*.desktop`; None se não for uma."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(text)
    if not parser.has_section("Desktop Entry"):
        return None
    entry = parser["Desktop Entry"]
    category = entry.get("X-KDE-System-Settings-Category", "")
    if not category:
        return None
    return Category(
        id=category,
        name=localized(entry, "Name", langs) or category,
        parent=entry.get("X-KDE-System-Settings-Parent-Category", ""),
        weight=_number(entry.get("X-KDE-Weight"), 100),
    )


def read_categories(directory: Path, langs: Sequence[str]) -> dict[str, Category]:
    result: dict[str, Category] = {}
    if not directory.is_dir():
        return result
    for path in sorted(directory.glob("*.desktop")):
        category = parse_category(path.read_text(encoding="utf-8"), langs)
        if category is not None:
            result[category.id] = category
    return result


def parse_module(
    metadata: Mapping[str, Any], path: str, kind: str, langs: Sequence[str], platform: str
) -> Module | None:
    """Um módulo a partir dos metadados do plugin; None se as Configurações do Sistema o escondem."""
    plugin = metadata.get("KPlugin")
    if not isinstance(plugin, Mapping):
        return None
    module_id = path.rsplit("/", 1)[-1]
    category = metadata.get("X-KDE-System-Settings-Parent-Category")
    if module_id in EXCLUDED or not isinstance(category, str) or not category:
        return None
    form_factors = plugin.get("FormFactors")
    if isinstance(form_factors, list) and form_factors and "desktop" not in form_factors:
        return None
    platforms = metadata.get("X-KDE-OnlyShowOnQtPlatforms")
    if isinstance(platforms, list) and platforms and platform not in platforms:
        return None
    keywords = localized(metadata, "X-KDE-Keywords", langs)
    return Module(
        id=module_id,
        path=path,
        kind=kind,
        name=localized(plugin, "Name", langs) or module_id,
        description=localized(plugin, "Description", langs),
        icon=plugin.get("Icon") if isinstance(plugin.get("Icon"), str) else "",
        category=category,
        keywords=tuple(word.strip() for word in keywords.split(",") if word.strip()),
        weight=_number(metadata.get("X-KDE-Weight"), 100),
    )


def read_modules(
    plugin_roots: Iterable[Path], reader: MetadataReader, langs: Sequence[str], platform: str
) -> list[Module]:
    """Os módulos das pastas de plugins (a primeira que tiver um id vence, como no Qt)."""
    seen: dict[str, Module] = {}
    for root in plugin_roots:
        for relative, kind in PLUGIN_DIRS:
            directory = root / relative
            if not directory.is_dir():
                continue
            for file in sorted(directory.glob("*.so")):
                module_id = file.stem
                if module_id in seen:
                    continue
                metadata = reader(file)
                if metadata is None:
                    continue
                module = parse_module(metadata, f"{relative}/{module_id}", kind, langs, platform)
                if module is not None:
                    seen[module_id] = module
    return list(seen.values())


def top_category(category: str, categories: Mapping[str, Category]) -> str:
    """A categoria de cima de `category` (subindo pelos pais); ela mesma, se não for conhecida."""
    current = category
    for _ in range(len(categories) + 1):
        known = categories.get(current)
        if known is None or not known.parent or known.parent == "rootcategory":
            return current
        current = known.parent
    return current


def module_entry(module: Module) -> dict[str, object]:
    return {
        "id": module.id,
        "path": module.path,
        "kind": module.kind,
        "name": module.name,
        "description": module.description,
        "icon": module.icon,
    }


def sections(modules: Sequence[Module], categories: Mapping[str, Category]) -> list[dict[str, object]]:
    """As categorias de cima, na ordem do KDE, cada uma com os grupos (subcategorias) e módulos."""
    tops: dict[str, dict[str, list[Module]]] = {}
    for module in modules:
        top = top_category(module.category, categories)
        group = module.category if module.category != top else ""
        tops.setdefault(top, {}).setdefault(group, []).append(module)

    def weight(category: str) -> tuple[int, str]:
        known = categories.get(category)
        return (known.weight if known else 1000, category)

    result: list[dict[str, object]] = []
    for top in sorted(tops, key=weight):
        groups = []
        # Os módulos soltos na categoria de cima vêm antes das subcategorias.
        for group in sorted(tops[top], key=lambda g: (g != "", weight(g))):
            members = sorted(tops[top][group], key=lambda m: (m.weight, m.name.casefold()))
            known = categories.get(group)
            groups.append(
                {
                    "id": group,
                    "name": known.name if known else group,
                    "modules": [module_entry(m) for m in members],
                }
            )
        known_top = categories.get(top)
        result.append(
            {
                "id": top,
                "name": known_top.name if known_top else top,
                "glyph": CATEGORY_GLYPHS.get(top, DEFAULT_GLYPH),
                "groups": groups,
            }
        )
    return result


def search(modules: Sequence[Module], text: str) -> list[dict[str, object]]:
    """Os módulos cujo nome, descrição ou palavras-chave contêm todas as palavras de `text`."""
    words = [word for word in text.casefold().split() if word]
    if not words:
        return []

    def matches(module: Module) -> bool:
        haystack = " ".join((module.name, module.description, *module.keywords)).casefold()
        return all(word in haystack for word in words)

    found = [module for module in modules if matches(module)]
    # Quem tem a busca no nome vem primeiro.
    found.sort(key=lambda m: (not all(word in m.name.casefold() for word in words), m.name.casefold()))
    return [module_entry(module) for module in found]
