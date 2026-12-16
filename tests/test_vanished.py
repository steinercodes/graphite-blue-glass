"""Desfazer quando o que havia antes sumiu da máquina (pergunta do usuário em 2026-12-16).

Tema, cursor ou imagem registrados no `apply` podem ser removidos depois (pacote desinstalado,
arquivo apagado). As ferramentas do Plasma recusam um nome que não existe, e o revert parava no meio;
agora ele volta ao padrão do Plasma e avisa no plano. A pasta de sistema é a falsa do `user_env`.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from matiz_install import identity
from matiz_install.available import Available
from matiz_install.errors import InstallError
from matiz_install.installer import KVANTUM_TOOL, SPLASH_TOOL
from matiz_install.paths import Roots
from matiz_install.state import load_state
from tests.test_installer import Harness

GONE = "não existe mais nesta máquina"


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    return Harness(user_env, built)


def system(h: Harness) -> Path:
    return Path(h.env["XDG_DATA_DIRS"])


def output(h: Harness) -> str:
    return h.out.getvalue()


# --- Onde se procura ---------------------------------------------------------------


def test_available_looks_where_kde_looks(user_env: dict[str, str]) -> None:
    roots = Roots.from_env(user_env)
    sut = Available.from_env(roots, user_env)
    assert sut.color_scheme("BreezeDark") and sut.color_scheme("Meu"), "sistema e pasta do usuário"
    assert not sut.color_scheme("Sumido")
    assert sut.desktop_theme("default") and not sut.desktop_theme("Sumido")
    for odd in ("", ".", "..", "../color-schemes/BreezeDark", "a/b", "x\n"):
        assert not sut.color_scheme(odd), f"nome {odd!r} não vira caminho"
    # Cursores do usuário: só os de ~/.icons, como o plasma-apply-cursortheme 6.8.4.
    (roots.data / "icons/SoNoData/cursors").mkdir(parents=True)
    (roots.data / "icons/SoNoData/cursors/left_ptr").write_text("", encoding="utf-8")
    (roots.home / ".icons/NoIcons/cursors").mkdir(parents=True)
    (roots.home / ".icons/NoIcons/cursors/left_ptr").write_text("", encoding="utf-8")
    assert not sut.cursor_theme("SoNoData") and sut.cursor_theme("NoIcons")
    assert sut.cursor_theme("breeze_cursors")
    assert sut.image("https://exemplo/imagem.png"), "só file: é conferido"
    assert not sut.image((roots.home / "nada.png").as_uri())
    assert sut.splash_theme("None") and sut.splash_theme("org.kde.breeze.desktop")
    relative = Available.from_env(roots, {**user_env, "XDG_DATA_DIRS": "relativo"})
    assert relative.data_dirs == (roots.data,), "o XDG manda ignorar caminhos relativos"


# --- Cursores -------------------------------------------------------------------


def test_cursor_that_vanished_goes_back_to_the_plasma_default(h: Harness) -> None:
    assert h.installer.install("glass") == 0
    h.runner._set(*identity.CURSOR_KEY, "Sumido")
    assert h.installer.cursors_apply() == 0
    assert h.installer.cursors_revert(dry_run=True) == 0
    assert f"Sumido {GONE}; volta ao padrão do Plasma" in output(h)
    assert h.installer.cursors_revert() == 0
    assert ["plasma-apply-cursortheme", "breeze_cursors"] in h.runner.calls
    assert h.runner.value(*identity.CURSOR_KEY) is None
    state = load_state(h.roots)
    assert state is not None and state.cursors is None


def test_without_any_cursor_theme_only_the_key_is_removed(h: Harness) -> None:
    assert h.installer.install("glass") == 0
    h.runner._set(*identity.CURSOR_KEY, "Sumido")
    assert h.installer.cursors_apply() == 0
    shutil.rmtree(system(h) / "icons/breeze_cursors")
    calls = len(h.runner.calls)
    assert h.installer.cursors_revert() == 0
    assert all(call[0] != "plasma-apply-cursortheme" for call in h.runner.calls[calls:])
    assert h.runner.value(*identity.CURSOR_KEY) is None


# --- Papel de parede ------------------------------------------------------------------


def test_wallpaper_that_vanished_goes_back_to_the_default_image(h: Harness) -> None:
    assert h.installer.install("glass") == 0
    photo, lock = h.roots.home / "foto.png", h.roots.home / "bloqueio.png"
    photo.write_bytes(b"png")
    lock.write_bytes(b"png")
    h.runner.desktops[1] = {"plugin": "org.kde.image", "image": photo.as_uri()}
    h.runner.desktops[4] = {"plugin": "org.kde.potd", "image": ""}
    h.runner._set(*identity.LOCKSCREEN_KEY, lock.as_uri())
    assert h.installer.wallpaper_apply() == 0
    photo.unlink()
    lock.unlink()
    shutil.rmtree(system(h) / "plasma/wallpapers/org.kde.potd")  # plugin desinstalado
    assert h.installer.wallpaper_revert() == 0
    assert h.runner.desktops == {
        1: {"plugin": "org.kde.image", "image": ""},
        4: {"plugin": "org.kde.image", "image": ""},
        7: {"plugin": "org.kde.color", "image": ""},  # plugin que ainda existe: fica
    }
    assert h.runner.value(*identity.LOCKSCREEN_KEY) is None
    text = output(h)
    assert f"{photo.as_uri()} não existe mais" in text and "o plugin org.kde.potd não existe mais" in text
    assert f"tela de bloqueio: {lock.as_uri()} não existe mais" in text


# --- Esquema, tema do Plasma e Konsole no uninstall -----------------------------------------


def previous_scheme(h: Harness, name: str) -> Path:
    scheme = h.roots.data / "color-schemes" / f"{name}.colors"
    scheme.write_text("[General]\nName=Sumido\n", encoding="utf-8")
    (h.roots.config / "kdeglobals").write_text(f"[General]\nColorScheme={name}\n", encoding="utf-8")
    return scheme


def test_uninstall_with_a_vanished_color_scheme_uses_breeze_light(h: Harness) -> None:
    scheme = previous_scheme(h, "Sumido")
    assert h.installer.install("glass") == 0
    scheme.unlink()
    assert h.installer.uninstall() == 0
    assert h.active()[0] == "BreezeLight"
    assert f"aplicar esquema de cores BreezeLight (Sumido {GONE})" in output(h)
    assert load_state(h.roots) is None


def test_uninstall_without_any_scheme_left_still_needs_force(h: Harness) -> None:
    scheme = previous_scheme(h, "Sumido")
    assert h.installer.install("glass") == 0
    scheme.unlink()
    (system(h) / "color-schemes/BreezeLight.colors").unlink()
    with pytest.raises(InstallError, match="não há esquema de cores anterior"):
        h.installer.uninstall()
    assert load_state(h.roots) is not None, "nada foi removido"
    assert h.installer.uninstall(force=True) == 0


def test_uninstall_with_vanished_plasma_theme_and_konsole_profile(h: Harness) -> None:
    theme = h.roots.data / "plasma/desktoptheme/Sumido"
    theme.mkdir(parents=True)
    (theme / "metadata.json").write_text("{}", encoding="utf-8")
    (h.roots.config / "plasmarc").write_text("[Theme]\nname=Sumido\n", encoding="utf-8")
    (h.roots.config / "konsolerc").write_text("[Desktop Entry]\nDefaultProfile=Sumido.profile\n", encoding="utf-8")
    assert h.installer.install("glass") == 0
    shutil.rmtree(theme)
    assert h.installer.uninstall() == 0
    assert h.active()[1:] == ("default", None)
    text = output(h)
    assert f"aplicar tema do Plasma default (Sumido {GONE})" in text
    assert f"perfil padrão de fábrica (Sumido.profile {GONE})" in text


# --- Estilo e tela de abertura ---------------------------------------------------------


def test_style_revert_with_vanished_icons_and_kvantum_theme(h: Harness) -> None:
    h.runner.tools.add(KVANTUM_TOOL)
    assert h.installer.install("glass") == 0
    (h.roots.config / "Kvantum").mkdir()
    (h.roots.config / "Kvantum/kvantum.kvconfig").write_text("[General]\ntheme=KvSumido\n", encoding="utf-8")
    h.runner._set("kdeglobals", "Icons", "Theme", "IconesSumidos")
    assert h.installer.settings_apply("style") == 0
    assert h.installer.settings_revert("style") == 0
    assert h.runner.value("Kvantum/kvantum.kvconfig", "General", "theme") is None
    assert h.runner.value("kdeglobals", "Icons", "Theme") is None
    text = output(h)
    assert f"KvSumido {GONE}" in text and f"IconesSumidos {GONE}" in text


def test_style_revert_keeps_themes_that_still_exist(h: Harness) -> None:
    h.runner.tools.add(KVANTUM_TOOL)
    assert h.installer.install("glass") == 0
    (h.roots.config / "Kvantum").mkdir()
    (h.roots.config / "Kvantum/kvantum.kvconfig").write_text("[General]\ntheme=KvArcDark\n", encoding="utf-8")
    h.runner._set("kdeglobals", "Icons", "Theme", "breeze-dark")
    assert h.installer.settings_apply("style") == 0
    assert h.installer.settings_revert("style") == 0
    assert h.runner.value("Kvantum/kvantum.kvconfig", "General", "theme") == "KvArcDark"
    assert h.runner.value("kdeglobals", "Icons", "Theme") == "breeze-dark"
    assert GONE not in output(h)


def test_splash_revert_with_a_vanished_theme(h: Harness) -> None:
    h.runner.tools.add(SPLASH_TOOL)
    assert h.installer.install("glass") == 0
    h.runner._set("ksplashrc", "KSplash", "Engine", "KSplashQML")
    h.runner._set("ksplashrc", "KSplash", "Theme", "TemaSumido")
    assert h.installer.settings_apply("splash") == 0
    assert h.installer.uninstall() == 0, "o uninstall também usa o padrão"
    assert h.runner.value("ksplashrc", "KSplash", "Theme") is None
    assert h.runner.value("ksplashrc", "KSplash", "Engine") == "KSplashQML"
    assert f"TemaSumido {GONE}" in output(h)
