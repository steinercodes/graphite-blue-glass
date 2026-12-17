"""Catálogo dos módulos do KDE nas Configurações do Matiz (ADR 0020)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from matiz_settings import catalog

LANGS = ["pt_BR", "pt"]


def category_file(cid: str, parent: str, weight: int, name: str) -> str:
    return (
        "[Desktop Entry]\nType=Service\n"
        f"X-KDE-System-Settings-Category={cid}\nX-KDE-System-Settings-Parent-Category={parent}\n"
        f"X-KDE-Weight={weight}\nName=English {cid}\nName[pt_BR]={name}\n"
    )


def metadata(name: str, category: str, **extra: Any) -> dict[str, Any]:
    plugin = {"Name": f"en {name}", "Name[pt_BR]": name, "Description[pt_BR]": f"sobre {name}", "Icon": "x"}
    plugin.update(extra.pop("plugin", {}))
    return {"KPlugin": plugin, "X-KDE-System-Settings-Parent-Category": category, **extra}


@pytest.fixture
def categories(tmp_path: Path) -> dict[str, catalog.Category]:
    files = {
        "appearance": category_file("appearance", "", 40, "Aparência e estilo"),
        "themes": category_file("themes", "appearance", 20, "Cores e temas"),
        "network": category_file("network", "", 30, "Rede"),
        "root": category_file("rootcategory", "", 1, "Raiz"),
    }
    for name, text in files.items():
        (tmp_path / f"{name}.desktop").write_text(text, encoding="utf-8")
    (tmp_path / "broken.desktop").write_text("[Desktop Entry]\nName=sem categoria\n", encoding="utf-8")
    return catalog.read_categories(tmp_path, LANGS)


def test_languages_come_from_the_environment() -> None:
    assert catalog.languages({"LANGUAGE": "pt_BR:en", "LANG": "de_DE.UTF-8"}) == ["pt_BR", "pt", "en"]
    assert catalog.languages({"LANG": "it_IT.UTF-8"}) == ["it_IT", "it"]
    assert catalog.languages({"LANG": "C.UTF-8"}) == []


def test_reads_categories_and_their_parents(categories: dict[str, catalog.Category]) -> None:
    assert set(categories) == {"appearance", "themes", "network", "rootcategory"}
    assert categories["themes"] == catalog.Category("themes", "Cores e temas", "appearance", 20)


def test_hides_what_the_kde_settings_hide() -> None:
    def parse(data: dict[str, Any], path: str = "plasma/kcms/systemsettings/kcm_x") -> catalog.Module | None:
        return catalog.parse_module(data, path, "qml", LANGS, "wayland")

    assert parse(metadata("Cores", "themes")) is not None
    assert parse({"KPlugin": {"Name": "sem categoria"}}) is None
    assert parse(metadata("Celular", "network", plugin={"FormFactors": ["handset"]})) is None
    assert parse(metadata("X11", "display", **{"X-KDE-OnlyShowOnQtPlatforms": ["xcb"]})) is None
    assert parse(metadata("Início", "x"), "plasma/kcms/systemsettings/kcm_landingpage") is None


def test_module_texts_follow_the_language() -> None:
    data = metadata("Cores", "themes", **{"X-KDE-Keywords": "color", "X-KDE-Keywords[pt_BR]": "cor, destaque"})
    module = catalog.parse_module(data, "plasma/kcms/systemsettings/kcm_colors", "qml", LANGS, "wayland")
    assert module is not None
    assert (module.id, module.name, module.description, module.keywords) == (
        "kcm_colors",
        "Cores",
        "sobre Cores",
        ("cor", "destaque"),
    )
    english = catalog.parse_module(data, "plasma/kcms/systemsettings/kcm_colors", "qml", ["it"], "wayland")
    assert english is not None and english.name == "en Cores"


def test_reads_plugins_from_both_folders(tmp_path: Path) -> None:
    qml = tmp_path / "plasma/kcms/systemsettings"
    widgets = tmp_path / "plasma/kcms/systemsettings_qwidgets"
    qml.mkdir(parents=True)
    widgets.mkdir(parents=True)
    for path in (qml / "kcm_colors.so", widgets / "kcm_net.so", qml / "kcm_broken.so"):
        path.write_bytes(b"")
    data = {"kcm_colors": metadata("Cores", "themes"), "kcm_net": metadata("Rede", "network")}
    modules = catalog.read_modules([tmp_path], lambda path: data.get(path.stem), LANGS, "wayland")
    assert {(m.id, m.kind, m.path) for m in modules} == {
        ("kcm_colors", "qml", "plasma/kcms/systemsettings/kcm_colors"),
        ("kcm_net", "widgets", "plasma/kcms/systemsettings_qwidgets/kcm_net"),
    }


def test_groups_modules_under_the_top_categories(categories: dict[str, catalog.Category]) -> None:
    def module(mid: str, name: str, category: str, weight: int = 100) -> catalog.Module:
        return catalog.Module(mid, f"p/{mid}", "qml", name, "", "", category, (), weight)

    modules = [
        module("kcm_icons", "Ícones", "themes", 30),
        module("kcm_colors", "Cores", "themes", 20),
        module("kcm_style", "Estilo", "appearance"),
        module("kcm_net", "Conexões", "network"),
        module("kcm_lost", "Perdido", "unknown"),
    ]
    result = catalog.sections(modules, categories)
    assert [s["id"] for s in result] == ["network", "appearance", "unknown"]
    appearance = result[1]
    assert appearance["name"] == "Aparência e estilo" and appearance["glyph"] == "appearance"
    groups = appearance["groups"]
    assert isinstance(groups, list)
    # Os soltos na categoria de cima vêm antes das subcategorias; nelas, pelo peso.
    assert [(g["id"], [m["id"] for m in g["modules"]]) for g in groups] == [
        ("", ["kcm_style"]),
        ("themes", ["kcm_colors", "kcm_icons"]),
    ]
    assert result[2]["glyph"] == catalog.DEFAULT_GLYPH


def test_search_matches_names_descriptions_and_keywords() -> None:
    modules = [
        catalog.Module("kcm_colors", "p/c", "qml", "Cores", "Esquema de cores", "", "themes", ("destaque",), 1),
        catalog.Module("kcm_mouse", "p/m", "qml", "Mouse", "Ponteiro e cores do cursor", "", "input", (), 1),
    ]
    assert [m["id"] for m in catalog.search(modules, "cores")] == ["kcm_colors", "kcm_mouse"]
    assert [m["id"] for m in catalog.search(modules, "DESTAQUE")] == ["kcm_colors"]
    assert [m["id"] for m in catalog.search(modules, "cursor cores")] == ["kcm_mouse"]
    assert catalog.search(modules, "  ") == []


SYSTEM_PLUGINS = Path("/usr/lib/qt6/plugins")


@pytest.mark.skipif(
    not (SYSTEM_PLUGINS / "plasma/kcms/systemsettings/kcm_colors.so").exists() or not catalog.CATEGORY_DIR.is_dir(),
    reason="Configurações do Sistema do KDE não instaladas",
)
def test_reads_the_installed_kde_modules() -> None:
    """Só leitura dos plugins instalados (Plasma 6.8.4 no ambiente de referência)."""
    pytest.importorskip("PySide6")
    from matiz_settings.app import read_metadata

    langs = ["pt_BR", "pt"]
    modules = catalog.read_modules([SYSTEM_PLUGINS], read_metadata, langs, "wayland")
    by_id = {m.id: m for m in modules}
    assert by_id["kcm_colors"].kind == "qml" and by_id["kcm_colors"].name == "Cores"
    assert by_id["kcm_networkmanagement"].kind == "widgets"
    assert "kcm_landingpage" not in by_id
    tops = [s["id"] for s in catalog.sections(modules, catalog.read_categories(catalog.CATEGORY_DIR, langs))]
    assert tops[:3] == ["input-devices", "hardware", "network"]
