"""Troca de tema pelo `install --theme` (ADR 0018), sobre um HOME temporário e um KDE simulado.

A troca reaplica o que está aplicado, passa ao tema novo os cursores e o papel de parede que ainda
eram do tema que sai, e só remove os arquivos dele depois que a sessão usa os novos.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from matiz.themes import DEFAULT_THEME
from matiz_install import identity
from matiz_install import installer as installer_module
from matiz_install.errors import InstallError
from matiz_install.installer import LEGACY_THEME, Installer
from matiz_install.kde import Kde
from matiz_install.state import IN_PROGRESS, INSTALLED, STATE_FILE, load_state, save_state
from tests.test_installer import Harness

OBSIDIANA_FILES = (
    "color-schemes/ObsidianaGlass.colors",
    "plasma/desktoptheme/ObsidianaGlass/metadata.json",
    "konsole/Obsidiana.profile",
    "wallpapers/Obsidiana/metadata.json",
)
BRASA_FILES = (
    "color-schemes/BrasaGlass.colors",
    "plasma/desktoptheme/BrasaGlass/metadata.json",
    "konsole/Brasa.profile",
    "wallpapers/Brasa/metadata.json",
)
SETTINGS = ("decoration", "dolphin", "style", "splash")


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    return Harness(user_env, built)


def installer(h: Harness, theme: str | None = None) -> Installer:
    return Installer(h.roots, Kde(h.runner), h.build_dir, h.out, h.confirm, h.env, theme=theme)


def install_everything(h: Harness, theme: str | None = None) -> None:
    """Um tema (padrão: Obsidiana) Glass com tudo o que se aplica à parte, como no desktop de referência."""
    h.runner.tools.update({"kvantummanager", "ksplashqml"})
    first = installer(h, theme)
    assert first.install("glass") == 0
    for name in SETTINGS:
        assert first.settings_apply(name) == 0
    assert first.fonts_apply() == 0 and first.cursors_apply() == 0 and first.wallpaper_apply() == 0


def wallpaper_uri(h: Harness, package: str) -> str:
    return (h.data(f"wallpapers/{package}")).as_uri()


def session(h: Harness) -> dict[str, str | None]:
    value = h.runner.value
    return {
        "scheme": value("kdeglobals", "General", "ColorScheme"),
        "plasma": value("plasmarc", "Theme", "name"),
        "konsole": value("konsolerc", "Desktop Entry", "DefaultProfile"),
        "icons": value("kdeglobals", "Icons", "Theme"),
        "kvantum": value("Kvantum/kvantum.kvconfig", "General", "theme"),
        "splash": value("ksplashrc", "KSplash", "Theme"),
        "cursors": value(*identity.CURSOR_KEY),
        "lockscreen": value(*identity.LOCKSCREEN_KEY),
        "desktop": h.runner.desktops[1]["image"],
    }


def test_switch_reapplies_everything_and_removes_the_old_theme_after(h: Harness) -> None:
    install_everything(h)
    before = load_state(h.roots)
    assert before is not None and before.theme == "obsidiana"

    assert installer(h, "brasa").install("glass") == 0
    out = h.out.getvalue()
    assert "Trocar o tema Obsidiana por Brasa Glass" in out
    assert "Concluído: Brasa Glass instalado." in out
    assert session(h) == {
        "scheme": "BrasaGlass",
        "plasma": "BrasaGlass",
        "konsole": "Brasa.profile",
        "icons": "Brasa",
        "kvantum": "BrasaGlass",
        "splash": "BrasaGlass",
        "cursors": "Brasa-cursors",
        "lockscreen": wallpaper_uri(h, "Brasa"),
        "desktop": wallpaper_uri(h, "Brasa"),
    }
    for path in BRASA_FILES:
        assert h.data(path).is_file(), path
    for path in OBSIDIANA_FILES:
        assert not h.data(path).exists(), path
    assert not (h.roots.home / ".icons/Obsidiana-cursors").exists()
    assert (h.roots.home / ".icons/Brasa-cursors/cursors/left_ptr").is_file()

    after = load_state(h.roots)
    assert after is not None and after.theme == "brasa" and after.status == INSTALLED
    assert not any(path.startswith(("konsole/Obsidiana", "wallpapers/Obsidiana")) for path in after.files)
    # Os pontos de volta são os de antes do Matiz: desfazer volta ao Breeze, não ao Obsidiana.
    assert after.previous == before.previous
    for name in ("fonts", "cursors", "wallpaper", *SETTINGS):
        assert getattr(after, name) == getattr(before, name), name


def test_uninstall_after_a_switch_returns_to_what_was_there_before_the_first_install(h: Harness) -> None:
    original = session(h)
    install_everything(h)
    assert installer(h, "brasa").install("glass") == 0
    assert installer(h).uninstall() == 0
    now = session(h)
    assert now["scheme"] == "BreezeDark" and now["desktop"] == original["desktop"]
    assert now["cursors"] == original["cursors"] and now["kvantum"] == original["kvantum"]
    assert not any(h.data(path).exists() for path in (*OBSIDIANA_FILES, *BRASA_FILES))
    assert load_state(h.roots) is None


def test_choices_made_after_the_install_are_left_alone(h: Harness) -> None:
    install_everything(h)
    user_image = "file:///home/eu/Imagens/praia.jpg"
    h.runner.desktops[1]["image"] = user_image
    h.runner.run(
        ["kwriteconfig6", "--file", "kcminputrc", "--group", "Mouse", "--key", "cursorTheme", "--", "Breeze_Light"]
    )
    assert installer(h, "brasa").install("glass") == 0
    now = session(h)
    assert now["desktop"] == user_image, "o papel de parede escolhido pelo usuário fica"
    assert now["cursors"] == "Breeze_Light", "os cursores escolhidos pelo usuário ficam"
    assert now["lockscreen"] == wallpaper_uri(h, "Brasa"), "a tela de bloqueio ainda era do tema e muda"


def test_a_switch_needs_to_apply(h: Harness) -> None:
    install_everything(h)
    files = dict(load_state(h.roots).files)  # type: ignore[union-attr]
    with pytest.raises(InstallError, match="trocar de tema exige aplicar na sessão"):
        installer(h, "brasa").install("glass", apply=False)
    assert load_state(h.roots).files == files  # type: ignore[union-attr]


def test_a_failed_switch_keeps_the_old_files_and_can_be_repeated(h: Harness) -> None:
    install_everything(h)
    h.runner.failing.add("plasma-apply-cursortheme")
    with pytest.raises(InstallError, match=r"Repita `install --theme brasa --mode glass`"):
        installer(h, "brasa").install("glass")
    state = load_state(h.roots)
    assert state is not None and state.theme == "obsidiana", "continua sendo uma troca"
    for path in (*OBSIDIANA_FILES, *BRASA_FILES):
        assert h.data(path).is_file(), f"{path}: nada sai antes de a sessão usar o tema novo"
    assert all(path in state.files for path in (*OBSIDIANA_FILES, *BRASA_FILES))

    h.runner.failing.clear()
    assert installer(h, "brasa").install("glass") == 0
    assert session(h)["cursors"] == "Brasa-cursors"
    assert not any(h.data(path).exists() for path in OBSIDIANA_FILES)
    assert load_state(h.roots).theme == "brasa"  # type: ignore[union-attr]


def test_without_theme_install_keeps_the_installed_one(h: Harness) -> None:
    install_everything(h)
    assert installer(h, "brasa").install("glass") == 0
    h.out.truncate(0)
    assert installer(h).install("solid") == 0
    assert "Atualizar Brasa Solid" in h.out.getvalue()
    assert session(h)["scheme"] == "BrasaSolid"


def test_unknown_theme_changes_nothing(h: Harness) -> None:
    install_everything(h)
    files = dict(load_state(h.roots).files)  # type: ignore[union-attr]
    with pytest.raises(InstallError, match="o tema 'sumido' não está no build"):
        installer(h, "sumido").install("glass")
    assert load_state(h.roots).files == files  # type: ignore[union-attr]


def test_status_names_the_installed_theme(h: Harness) -> None:
    install_everything(h)
    assert installer(h, "brasa").install("glass") == 0
    assert installer(h).status_data()["theme"] == "brasa"
    h.out.truncate(0)
    assert installer(h).status() == 0
    assert "Brasa" in h.out.getvalue()


class TestLegacyRecord:
    """Um registro de antes dos temas (sem `theme`): o Graphite Blue, que o build não tem mais."""

    @pytest.fixture
    def legacy(self, h: Harness) -> Harness:
        # Arquivos com outros nomes (os do Brasa), como os GraphiteBlue* da máquina de referência:
        # a troca para o Obsidiana precisa remover e reapontar de verdade.
        install_everything(h, "brasa")
        state = load_state(h.roots)
        assert state is not None
        state.theme = None
        save_state(h.roots, state)
        raw = json.loads((h.roots.state / STATE_FILE).read_text(encoding="utf-8"))
        assert raw.get("theme") is None
        return h

    def test_commands_that_need_the_build_refuse(self, legacy: Harness) -> None:
        for call in (
            lambda i: i.settings_apply("style"),
            lambda i: i.set_mode("solid"),
            lambda i: i.layout_apply(),
        ):
            with pytest.raises(InstallError) as caught:
                call(installer(legacy))
            assert str(caught.value) == LEGACY_THEME.format(theme=DEFAULT_THEME)

    def test_status_and_uninstall_still_work(self, legacy: Harness) -> None:
        assert installer(legacy).status() == 0
        assert "Graphite Blue" in legacy.out.getvalue()
        assert installer(legacy).status_data()["theme"] == ""
        assert installer(legacy).uninstall() == 0
        assert session(legacy)["scheme"] == "BreezeDark"

    def test_install_switches_to_the_default_theme(self, legacy: Harness) -> None:
        legacy.out.truncate(0)
        assert installer(legacy).install("glass") == 0
        assert "Trocar o tema Graphite Blue por Obsidiana Glass" in legacy.out.getvalue()
        state = load_state(legacy.roots)
        assert state is not None and state.theme == "obsidiana"
        now = session(legacy)
        assert now["scheme"] == "ObsidianaGlass" and now["cursors"] == "Obsidiana-cursors"
        assert now["icons"] == "Obsidiana" and now["desktop"] == wallpaper_uri(legacy, "Obsidiana")
        assert not any(legacy.data(path).exists() for path in BRASA_FILES), "os arquivos antigos saem"


ICON_SIZE = "dolphinrc/IconsMode/IconSize"


def forget_icon_size(h: Harness) -> None:
    """Como um registro de antes de o Dolphin ganhar `IconSize` nos tokens, com 32 escolhido pelo usuário."""
    state = load_state(h.roots)
    assert state is not None and state.dolphin is not None
    del state.dolphin[ICON_SIZE]
    save_state(h.roots, state)
    write = ["kwriteconfig6", "--file", "dolphinrc", "--group", "IconsMode", "--key", "IconSize", "--", "32"]
    h.runner.run(write)


@pytest.mark.parametrize("again", ["apply", "switch"])
def test_keys_added_to_a_set_later_are_recorded_before_they_are_written(h: Harness, again: str) -> None:
    install_everything(h)
    forget_icon_size(h)
    if again == "apply":
        assert installer(h).settings_apply("dolphin") == 0
        assert "As chaves novas desde o primeiro `dolphin apply` também ficam registradas." in h.out.getvalue()
    else:
        assert installer(h, "brasa").install("glass") == 0
        assert "Chaves novas desde o `apply` ficam registradas antes de gravadas: dolphin." in h.out.getvalue()
    assert h.runner.value("dolphinrc", "IconsMode", "IconSize") == "48"
    state = load_state(h.roots)
    assert state is not None and state.dolphin is not None and state.dolphin[ICON_SIZE] == "32"
    assert installer(h).settings_revert("dolphin") == 0
    assert h.runner.value("dolphinrc", "IconsMode", "IconSize") == "32", "o revert volta ao valor do usuário"


# --- Interrupções, falhas e build ilegível (revisão de 2026-12-16) ------------------------------


def test_switch_interrupted_during_the_session_steps_is_completed_by_repeating(
    h: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_everything(h)

    def interrupt(self: Installer, target: str) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(Installer, "_switch_cursor", interrupt)
        with pytest.raises(KeyboardInterrupt):
            installer(h, "brasa").install("glass")
    state = load_state(h.roots)
    assert state is not None and state.status == IN_PROGRESS and state.theme == "obsidiana"
    assert all(h.data(path).is_file() for path in OBSIDIANA_FILES), "nada sai antes de a sessão usar o novo"
    assert installer(h, "brasa").install("glass") == 0
    now = session(h)
    assert now["cursors"] == "Brasa-cursors" and now["desktop"] == wallpaper_uri(h, "Brasa")
    assert not any(h.data(path).exists() for path in OBSIDIANA_FILES)


@pytest.mark.parametrize("again", [None, "brasa"])
def test_switch_interrupted_while_writing_files_can_go_either_way(
    h: Harness, monkeypatch: pytest.MonkeyPatch, again: str | None
) -> None:
    install_everything(h)
    real = installer_module.atomic_write
    calls = []

    def full_disk(path: Path, data: bytes, *args: object, **kwargs: object) -> None:
        calls.append(path)
        if len(calls) == 5:
            raise OSError(28, "disco cheio")
        real(path, data, *args, **kwargs)  # type: ignore[arg-type]

    with monkeypatch.context() as patch:
        patch.setattr(installer_module, "atomic_write", full_disk)
        with pytest.raises(OSError, match="disco cheio"):
            installer(h, "brasa").install("glass")
    assert installer(h, again).install("glass") == 0
    expected = "Brasa" if again else "Obsidiana"
    gone = OBSIDIANA_FILES if again else BRASA_FILES
    now = session(h)
    assert now["scheme"] == f"{expected}Glass" and now["icons"] == expected and now["cursors"] == f"{expected}-cursors"
    assert not any(h.data(path).exists() for path in gone)
    assert load_state(h.roots).theme == expected.lower()  # type: ignore[union-attr]


@pytest.mark.parametrize("back", ["install", "mode"])
def test_back_to_the_old_theme_after_a_failed_switch_leaves_nothing_pointing_at_removed_files(
    h: Harness, back: str
) -> None:
    install_everything(h)
    h.runner.failing.add("plasma-apply-cursortheme")
    with pytest.raises(InstallError, match="para concluir a troca"):
        installer(h, "brasa").install("glass")
    assert load_state(h.roots).status == IN_PROGRESS  # type: ignore[union-attr]
    h.runner.failing.clear()
    assert (installer(h).install("glass") if back == "install" else installer(h).set_mode("glass")) == 0
    now = session(h)
    assert now["scheme"] == "ObsidianaGlass" and now["icons"] == "Obsidiana" and now["kvantum"] == "ObsidianaGlass"
    assert now["splash"] == "ObsidianaGlass" and now["cursors"] == "Obsidiana-cursors"
    assert not any(h.data(path).exists() for path in BRASA_FILES)


def test_choices_from_system_settings_follow_the_theme(h: Harness) -> None:
    """Cursores e ícones do tema escolhidos fora do instalador (sem `cursors`/`style apply`) também mudam."""
    h.runner.tools.update({"kvantummanager", "ksplashqml"})
    assert installer(h).install("glass") == 0
    for entry, value in (
        (identity.CURSOR_KEY, "Obsidiana-cursors"),
        (("kdeglobals", "Icons", "Theme"), "Obsidiana"),
        (("Kvantum/kvantum.kvconfig", "General", "theme"), "ObsidianaGlass"),
        (("ksplashrc", "KSplash", "Theme"), "ObsidianaGlass"),
        (("kdeglobals", "KDE", "LookAndFeelPackage"), "ObsidianaGlass"),
    ):
        file, group, key = entry
        h.runner.run(["kwriteconfig6", "--file", file, "--group", group, "--key", key, "--", value])
    assert installer(h, "brasa").install("glass") == 0
    now = session(h)
    assert now["cursors"] == "Brasa-cursors" and now["icons"] == "Brasa"
    assert now["kvantum"] == "BrasaGlass" and now["splash"] == "BrasaGlass"
    assert h.runner.value("kdeglobals", "KDE", "LookAndFeelPackage") == "BrasaGlass"


@pytest.mark.parametrize("broken", ["corrompido", "ausente"])
def test_status_and_uninstall_do_not_need_a_readable_build(h: Harness, tmp_path: Path, broken: str) -> None:
    install_everything(h)
    h.build_dir = tmp_path / "build"
    if broken == "corrompido":
        h.build_dir.mkdir()
        (h.build_dir / "manifest.json").write_text("{não é json", encoding="utf-8")
    assert installer(h).status() == 0
    assert "obsidiana: instalado" in h.out.getvalue(), "sem o build, o tema aparece pela pasta"
    assert installer(h).uninstall() == 0
    assert session(h)["scheme"] == "BreezeDark"
