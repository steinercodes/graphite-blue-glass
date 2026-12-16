"""Temas em themes/<nome>/ (ADR 0018): herança, validação e o build com vários temas."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from matiz import build, themes
from matiz.errors import ValidationError
from tests.conftest import REPO_ROOT, SRC_DIR, THEMES_DIR


def write_theme(root: Path, slug: str, text: str) -> None:
    (root / slug).mkdir(parents=True)
    (root / slug / "tokens.toml").write_text(text, encoding="utf-8")


@pytest.fixture
def themes_copy(tmp_path: Path) -> Path:
    """A pasta themes/ real, numa cópia que o teste pode alterar."""
    target = tmp_path / "themes"
    shutil.copytree(THEMES_DIR, target)
    return target


def test_project_themes() -> None:
    assert themes.available(THEMES_DIR) == ["brasa", "obsidiana"]
    loaded = themes.load_themes(THEMES_DIR)
    assert {slug: (t.name, t.id) for slug, t in loaded.items()} == {
        "brasa": ("Brasa", "Brasa"),
        "obsidiana": ("Obsidiana", "Obsidiana"),
    }
    assert themes.DEFAULT_THEME in loaded


def test_derived_theme_changes_only_what_it_declares() -> None:
    base, derived = themes.load_theme(THEMES_DIR, "obsidiana"), themes.load_theme(THEMES_DIR, "brasa")
    assert derived.colors["color.accent.base"].hex == "#FFB454"
    assert base.colors["color.accent.base"].hex == "#BD93F9"
    assert derived.colors["color.surface.window"] == base.colors["color.surface.window"], "o resto vem da base"
    assert derived.contrast == base.contrast, "as regras de contraste vêm da base"
    assert derived.modes == base.modes


def test_derived_theme_must_still_pass_contrast(themes_copy: Path) -> None:
    write_theme(
        themes_copy,
        "apagado",
        '[meta]\nname = "Apagado"\nid = "Apagado"\nextends = "obsidiana"\n[palette]\npearl = "#30323A"\n',
    )
    with pytest.raises(ValidationError, match=r"contraste\[glass\] texto principal"):
        build.plan(themes.load_theme(themes_copy, "apagado"), SRC_DIR)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[meta]\nname = "X"\nid = "X"\nextends = "sumido"\n', "não encontrado"),
        ('[meta]\nname = "X"\nid = "X"\nextends = "../obsidiana"\n', "nome da pasta"),
        ('[meta]\nname = "X"\nid = "X"\nextends = "obsidiana"\nautor = "eu"\n', "desconhecida"),
        ('[meta]\nname = "X"\nid = "X"\nextends = "obsidiana"\n[geometry]\nnao_existe = 1\n', "chave desconhecida"),
        ('[meta]\nname = "X"\nid = "X"\nextends = "obsidiana"\n[[contrast]]\nfg = "a"\n', "não pode ser alterado"),
    ],
)
def test_bad_derived_themes_are_refused(themes_copy: Path, text: str, message: str) -> None:
    write_theme(themes_copy, "ruim", text)
    with pytest.raises(ValidationError, match=message):
        themes.load_theme(themes_copy, "ruim")


def test_circular_inheritance_is_refused(themes_copy: Path) -> None:
    write_theme(themes_copy, "a", '[meta]\nname = "A"\nid = "A"\nextends = "b"\n')
    write_theme(themes_copy, "b", '[meta]\nname = "B"\nid = "B"\nextends = "a"\n')
    with pytest.raises(ValidationError, match="herança circular: a -> b -> a"):
        themes.load_theme(themes_copy, "a")


def test_theme_names_never_become_paths(themes_copy: Path) -> None:
    for slug in ("../obsidiana", "Obsidiana", "", "a/b", "-x"):
        with pytest.raises(ValidationError, match="nome de tema inválido"):
            themes.load_theme(themes_copy, slug)
    (themes_copy / "Maiusculo").mkdir()
    (themes_copy / "Maiusculo" / "tokens.toml").write_text("", encoding="utf-8")
    (themes_copy / "vazio").mkdir()
    assert themes.available(themes_copy) == ["brasa", "obsidiana"], "só pastas válidas com tokens.toml"


def test_repeated_ids_are_refused(themes_copy: Path) -> None:
    write_theme(themes_copy, "copia", '[meta]\nname = "Cópia"\nid = "Obsidiana"\nextends = "obsidiana"\n')
    with pytest.raises(ValidationError, match=r"meta\.id 'Obsidiana' repete o do tema"):
        themes.load_themes(themes_copy)


def test_build_has_one_folder_per_theme_with_its_info(tmp_path: Path) -> None:
    plan = build.plan_themes(themes.load_themes(THEMES_DIR), SRC_DIR)
    assert {path.split("/", 1)[0] for path in plan.files} == {"brasa", "obsidiana"}
    assert json.loads(plan.files["brasa/theme.json"]) == {"slug": "brasa", "name": "Brasa", "id": "Brasa"}
    assert "brasa/glass/color-schemes/BrasaGlass.colors" in plan.files
    assert "obsidiana/solid/sddm/Obsidiana/Main.qml" in plan.files


def test_building_over_a_build_from_before_the_themes_removes_the_old_layout(tokens: object, tmp_path: Path) -> None:
    """O build/ do repositório tinha build/<modo>/: o primeiro `make build` com temas tira o que era do gerador."""
    out = tmp_path / "build"
    build.write(build.plan(themes.load_theme(THEMES_DIR, "obsidiana"), SRC_DIR), out, REPO_ROOT)
    assert (out / "glass").is_dir()
    (out / "meu-arquivo.txt").write_text("não é do gerador", encoding="utf-8")
    build.write(build.plan_themes(themes.load_themes(THEMES_DIR, ["obsidiana"]), SRC_DIR), out, REPO_ROOT)
    assert not (out / "glass").exists() and not (out / "solid").exists()
    assert (out / "obsidiana/glass/color-schemes/ObsidianaGlass.colors").is_file()
    assert (out / "meu-arquivo.txt").is_file(), "o que não era do gerador fica"


@pytest.mark.parametrize(
    "name",
    ['X", "Id": "org.kde.breeze.desktop', "Nome\nquebrado", "<b>Negrito</b>", "Barra/no nome", " Espaço", "a" * 49, ""],
)
def test_theme_names_that_would_break_generated_files_are_refused(themes_copy: Path, name: str) -> None:
    """O nome vai sem escape para metadata.json, QML e INI: aspas, barras, tags e quebras de linha são recusadas."""
    write_theme(themes_copy, "ruim", f'[meta]\nname = {json.dumps(name)}\nid = "Ruim"\nextends = "obsidiana"\n')
    with pytest.raises(ValidationError, match=r"meta\.name"):
        themes.load_theme(themes_copy, "ruim")


@pytest.mark.parametrize("name", ["Brasa", "Noite d'Água (2)", "Mar-e-Céu + 1"])
def test_ordinary_theme_names_are_accepted(themes_copy: Path, name: str) -> None:
    write_theme(themes_copy, "bom", f'[meta]\nname = {json.dumps(name)}\nid = "Bom"\nextends = "obsidiana"\n')
    assert themes.load_theme(themes_copy, "bom").name == name
