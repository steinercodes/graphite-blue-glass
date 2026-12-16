"""Núcleo do editor (editor/matiz_editor), testado sem interface gráfica (docs/editor.md)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from matiz.errors import ValidationError
from matiz.tokens import load_tokens
from matiz_editor.session import HEADER, EditorError, Session
from matiz_editor.toml_writer import dumps
from tests.conftest import REPO_ROOT

THEMES = REPO_ROOT / "themes"
DEFAULTS = THEMES / "obsidiana" / "tokens.toml"


@pytest.fixture
def overrides(tmp_path: Path) -> Path:
    return tmp_path / "graphite-blue-glass" / "overrides.toml"


@pytest.fixture
def session(overrides: Path) -> Session:
    return Session(THEMES, "obsidiana", overrides)


def test_toml_writer_round_trips_every_supported_type() -> None:
    data = {
        "palette": {"violet": "#BD93F9", 'aspas "e" \\barra': "a\tb\nc"},
        "layout": {"dock": {"apps": ["preferred://browser", "x"], "icon_size": 48}},
        "modes": {"glass": {"level": 0.55, "blur": False}},
        "vazia": {},
    }
    text = dumps(data)
    assert tomllib.loads(text) == {k: v for k, v in data.items() if v}
    assert dumps(data) == text, "determinístico"
    with pytest.raises(ValueError, match="não finito"):
        dumps({"a": float("nan")})
    with pytest.raises(TypeError, match="não suportado"):
        dumps({"a": None})


def test_new_session_has_no_changes_and_every_editable_token(session: Session) -> None:
    fields = {field.path: field for field in session.fields()}
    assert fields["palette.violet"].default == fields["palette.violet"].value
    assert "modes.glass.level" in fields and "decoration.title_alignment" in fields
    assert not any(path.startswith(("meta.", "contrast")) for path in fields)
    assert not session.dirty and session.changes() == [] and session.overrides() == {}
    assert session.report().valid


def test_set_undo_redo_and_reset(session: Session) -> None:
    session.set("geometry.radius_large", 14)
    session.set("palette.violet", "#C4A1FF")
    assert session.overrides() == {"geometry": {"radius_large": 14}, "palette": {"violet": "#C4A1FF"}}
    assert session.undo() and session.value("palette.violet") == session.default("palette.violet")
    assert session.redo() and session.value("palette.violet") == "#C4A1FF"
    session.reset("geometry.radius_large")
    assert session.overrides() == {"palette": {"violet": "#C4A1FF"}}
    session.reset()
    assert session.overrides() == {}
    while session.undo():
        pass
    assert session.overrides() == {}
    assert not session.can_undo and session.can_redo


def test_new_edit_clears_redo_and_drag_merges_into_one_step(session: Session) -> None:
    for level in (0.45, 0.5, 0.55):
        session.set("modes.glass.level", level, merge=True)
    assert session.undo() and session.value("modes.glass.level") == 0.4
    assert not session.can_undo
    session.redo()
    session.undo()
    session.set("geometry.border_width", 2)
    assert not session.can_redo


def test_setting_the_default_value_removes_the_override(session: Session) -> None:
    session.set("geometry.radius_large", 14)
    session.set("geometry.radius_large", session.default("geometry.radius_large"))
    assert session.overrides() == {}


def test_wrong_types_and_unknown_tokens_are_refused(session: Session) -> None:
    with pytest.raises(EditorError, match="esperado int"):
        session.set("geometry.radius_large", "12")
    with pytest.raises(EditorError, match="esperado bool"):
        session.set("decoration.outline", 1)
    with pytest.raises(EditorError, match="desconhecido"):
        session.set("meta.name", "Outro")
    session.set("modes.glass.level", 1)  # inteiro onde o padrão é número decimal


def test_invalid_edit_is_reported_and_cannot_be_saved(session: Session, overrides: Path) -> None:
    session.set("palette.violet", "violeta")
    report = session.report()
    assert not report.valid and report.tokens is None
    assert any(issue.where == "palette.violet" for issue in report.issues)
    with pytest.raises(ValidationError):
        session.save()
    assert not overrides.exists()


def test_contrast_failure_blocks_saving(session: Session, overrides: Path) -> None:
    session.set("palette.pearl", "#3A3C44")  # texto principal quase da cor do fundo
    report = session.report()
    assert report.tokens is not None and not report.valid
    failing = [check for check in report.checks if not check.passed]
    assert failing and all(check.grade in {"falha", "texto grande"} for check in failing)
    with pytest.raises(ValidationError, match="contraste"):
        session.save()
    assert not overrides.exists()


def test_glass_range_never_offers_an_illegible_level(session: Session) -> None:
    report = session.report()
    assert session.glass_range(report) == (0.0, 1.0)
    # Texto secundário escuro: o Glass só continua legível em níveis menores.
    session.set("palette.haze", "#8F94AC")
    low = session.glass_range()
    assert low is not None and low[1] < 1.0
    assert session.report().tokens is not None


def test_save_writes_only_changes_atomically_and_keeps_the_previous_version(session: Session, overrides: Path) -> None:
    session.set("geometry.radius_large", 14)
    assert session.save() is None
    text = overrides.read_text(encoding="utf-8")
    assert text.startswith(HEADER)
    assert tomllib.loads(text) == {"geometry": {"radius_large": 14}}
    assert not session.dirty
    assert load_tokens(DEFAULTS, overrides).values["geometry.radius_large"] == 14

    session.set("decoration.title_alignment", "AlignCenter")
    assert [(c.path, c.saved, c.edited) for c in session.changes()] == [
        ("decoration.title_alignment", "AlignLeft", "AlignCenter")
    ]
    backup = session.save()
    assert backup is not None and tomllib.loads(backup.read_text(encoding="utf-8")) == {
        "geometry": {"radius_large": 14}
    }
    assert overrides.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in overrides.parent.iterdir() if p.name.endswith(".tmp")] == []


def test_reopening_restores_saved_overrides(session: Session, overrides: Path) -> None:
    session.set("layout.dock.icon_size", 56)
    session.save()
    again = Session(THEMES, "obsidiana", overrides)
    assert again.value("layout.dock.icon_size") == 56 and not again.dirty and not again.read_only


@pytest.mark.parametrize(
    "content",
    ["[geometry\nradius_large = 14\n", "[geometry]\nnao_existe = 1\n", '[meta]\nname = "Outro"\n'],
)
def test_corrupted_or_incompatible_file_opens_read_only(overrides: Path, content: str) -> None:
    overrides.parent.mkdir(parents=True)
    overrides.write_text(content, encoding="utf-8")
    session = Session(THEMES, "obsidiana", overrides)
    assert session.read_only and str(overrides) in (session.read_only_reason or "")
    with pytest.raises(EditorError, match="somente leitura"):
        session.set("geometry.radius_large", 14)
    with pytest.raises(EditorError, match="somente leitura"):
        session.save()
    assert overrides.read_text(encoding="utf-8") == content, "o arquivo nunca é consertado em silêncio"


def test_build_uses_the_generator_library(session: Session, tmp_path: Path) -> None:
    session.set("decoration.title_alignment", "AlignCenter")
    out = tmp_path / "build"
    changed = session.build(REPO_ROOT / "src", out, REPO_ROOT)
    assert changed
    generated = (out / "obsidiana" / "glass" / "installer" / "decoration.kconfig").read_text(encoding="utf-8")
    assert "TitleAlignment=AlignCenter" in generated
    assert session.build(REPO_ROOT / "src", out, REPO_ROOT) == [], "idempotente"


def test_field_specs_come_from_the_validation_schema(session: Session) -> None:
    specs = {field.path: field.spec for field in session.fields()}
    assert specs["palette.violet"].kind == "color" and specs["color.text.disabled"].kind == "color"
    assert specs["decoration.button_size"].options[-1] == "ButtonVeryLarge"
    assert (specs["layout.topbar.height"].minimum, specs["layout.topbar.height"].maximum) == (24, 64)
    assert specs["geometry.border_width"].minimum == 0 and specs["geometry.titlebar_height"].minimum == 1
    assert specs["modes.glass.level"].kind == "number" and specs["modes.glass.level"].maximum == 1.0
    assert specs["decoration.outline"].kind == "bool"
    assert specs["layout.dock.apps"].kind == "list"
    assert specs["typography.ui_family"].kind == "text"
    assert {spec.kind for spec in specs.values()} <= {"color", "choice", "int", "number", "bool", "list", "text"}


def test_contrast_checks_carry_the_colors_of_each_pair(session: Session) -> None:
    checks = session.report().checks
    assert checks and all(c.foreground.startswith("#") and len(c.background) == 7 for c in checks)
    glass = [c for c in checks if c.mode == "glass" and c.label == "texto principal na barra de título"]
    assert glass and glass[0].background != session.report().tokens.colors["color.surface.header"].hex  # type: ignore[union-attr]
