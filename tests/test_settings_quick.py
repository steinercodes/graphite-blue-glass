"""As páginas de sistema das Configurações usam a pasta do widget das configurações rápidas
(ADR 0020, etapa 4)."""

from __future__ import annotations

from pathlib import Path

from matiz_settings import quick


def widget(root: Path) -> Path:
    folder = root / "plasma/plasmoids" / quick.QUICK_WIDGET / "contents/ui"
    folder.mkdir(parents=True)
    (folder / "SoundSource.qml").write_text("Item {}\n")
    return folder


def test_the_repository_build_comes_before_the_installed_widget(tmp_path: Path) -> None:
    installed = widget(tmp_path / "data")
    built = widget(tmp_path / "build/solid")
    # O build vem junto com o código do app; o instalado pode ser de outra versão.
    assert quick.find_quick_ui([tmp_path / "build/glass", tmp_path / "build/solid"], [tmp_path / "data"]) == built
    assert quick.find_quick_ui([tmp_path / "nada"], [tmp_path / "vazio", tmp_path / "data"]) == installed


def test_a_folder_without_the_sources_does_not_count(tmp_path: Path) -> None:
    (tmp_path / "data/plasma/plasmoids" / quick.QUICK_WIDGET / "contents/ui").mkdir(parents=True)
    assert quick.find_quick_ui([], [tmp_path / "data"]) is None


def test_only_paths_inside_the_alias_are_redirected(tmp_path: Path) -> None:
    alias = tmp_path / "qml" / quick.ALIAS
    target = tmp_path / "widget/ui"
    assert quick.redirect(alias / "Glyph.qml", alias, target) == target / "Glyph.qml"
    assert quick.redirect(alias / "sub/qmldir", alias, target) == target / "sub/qmldir"
    assert quick.redirect(alias, alias, target) == target
    assert quick.redirect(tmp_path / "qml/Main.qml", alias, target) is None
    # Um nome que só começa igual não é a pasta.
    assert quick.redirect(tmp_path / "qml" / f"{quick.ALIAS}2/Glyph.qml", alias, target) is None
