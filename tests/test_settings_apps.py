"""Apps do dock e papel de parede do tema nas Configurações (ADR 0020, etapa 3)."""

from __future__ import annotations

from pathlib import Path

from matiz_settings import apps

LANGS = ["pt_BR", "pt"]


def desktop(name: str, *extra: str, kind: str = "Application") -> str:
    lines = ["[Desktop Entry]", f"Type={kind}", f"Name=en {name}", f"Name[pt_BR]={name}", "Icon=ico", *extra]
    return "\n".join(lines) + "\n"


def test_only_visible_applications_are_listed() -> None:
    assert apps.parse_desktop(desktop("Editor"), "x.desktop", LANGS) == apps.App("x.desktop", "Editor", "ico")
    assert apps.parse_desktop(desktop("Escondido", "NoDisplay=true"), "x.desktop", LANGS) is None
    assert apps.parse_desktop(desktop("Apagado", "Hidden=True"), "x.desktop", LANGS) is None
    assert apps.parse_desktop(desktop("Link", kind="Link"), "x.desktop", LANGS) is None
    assert apps.parse_desktop("isto não é um .desktop\n[", "x.desktop", LANGS) is None
    english = apps.parse_desktop(desktop("Editor"), "x.desktop", ["de"])
    assert english is not None and english.name == "en Editor"


def test_user_apps_come_first_and_ids_follow_the_folder(tmp_path: Path) -> None:
    user, system = tmp_path / "user", tmp_path / "system"
    (user / "applications").mkdir(parents=True)
    (system / "applications" / "kde").mkdir(parents=True)
    (user / "applications" / "a.desktop").write_text(desktop("Meu A"), encoding="utf-8")
    (system / "applications" / "a.desktop").write_text(desktop("A do sistema"), encoding="utf-8")
    (system / "applications" / "kde" / "b.desktop").write_text(desktop("bê"), encoding="utf-8")
    (system / "applications" / "c.desktop").write_text(desktop("Cê", "NoDisplay=true"), encoding="utf-8")
    found = apps.installed_apps([user, system, tmp_path / "falta"], LANGS)
    assert [(a.id, a.name) for a in found] == [("kde-b.desktop", "bê"), ("a.desktop", "Meu A")]
    assert found[0].uri == "applications:kde-b.desktop"


def test_dock_entries_get_names_and_missing_apps_are_marked() -> None:
    installed = {"org.kde.konsole.desktop": apps.App("org.kde.konsole.desktop", "Konsole", "utilities-terminal")}
    described = apps.describe(
        ["preferred://browser", "applications:org.kde.konsole.desktop", "applications:org.kde.elisa.desktop"],
        installed,
    )
    assert described == [
        {"uri": "preferred://browser", "name": "Navegador padrão", "icon": "internet-web-browser", "missing": False},
        {
            "uri": "applications:org.kde.konsole.desktop",
            "name": "Konsole",
            "icon": "utilities-terminal",
            "missing": False,
        },
        {"uri": "applications:org.kde.elisa.desktop", "name": "org.kde.elisa", "icon": "", "missing": True},
    ]


def test_theme_wallpaper_prefers_the_installed_package_and_the_widest_image(tmp_path: Path) -> None:
    def package(root: Path, *names: str) -> None:
        images = root / "Obsidiana" / "contents" / "images"
        images.mkdir(parents=True)
        for name in names:
            (images / name).write_bytes(b"x")

    data, build = tmp_path / "data", tmp_path / "build"
    package(build, "1920x1080.png")
    assert apps.theme_wallpaper([data], build, "Obsidiana") == build / "Obsidiana/contents/images/1920x1080.png"
    package(data / "wallpapers", "2560x1080.png", "5120x2160.png", "LEIA.txt")
    assert (
        apps.theme_wallpaper([data], build, "Obsidiana") == data / "wallpapers/Obsidiana/contents/images/5120x2160.png"
    )
    assert apps.theme_wallpaper([data], build, "Brasa") is None
