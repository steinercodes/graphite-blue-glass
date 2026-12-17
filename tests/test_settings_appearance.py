"""Página Aparência das Configurações (ADR 0020, etapa 2): edições em grupo, cor de destaque e o
app aberto fora da tela nas páginas do Matiz."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from matiz_editor import appearance
from matiz_editor.session import EditorError, Session
from tests.conftest import REPO_ROOT

THEMES = REPO_ROOT / "themes"


@pytest.fixture
def session(tmp_path: Path) -> Session:
    return Session(THEMES, "obsidiana", tmp_path / "overrides.toml")


# --- Sessão: várias mudanças numa edição só -------------------------------------------


def test_set_many_is_undone_and_redone_as_one_edit(session: Session) -> None:
    session.set("geometry.radius_small", 9)
    session.set_many({"color.accent.base": "{palette.cyan}", "color.state.focus": "{palette.cyan}"})
    assert session.undo()
    assert session.value("color.accent.base") == "{palette.violet}"
    assert session.value("color.state.focus") == "{palette.violet}"
    assert session.value("geometry.radius_small") == 9, "só o grupo volta"
    assert session.redo()
    assert session.value("color.state.focus") == "{palette.cyan}"


def test_set_many_with_a_wrong_type_changes_nothing(session: Session) -> None:
    with pytest.raises(EditorError):
        session.set_many({"color.accent.base": "{palette.cyan}", "geometry.radius_small": "grande"})
    assert session.value("color.accent.base") == "{palette.violet}"
    assert not session.can_undo


def test_drop_last_leaves_nothing_to_redo(session: Session) -> None:
    session.set_many({"color.accent.base": "{palette.cyan}"})
    assert session.drop_last()
    assert session.value("color.accent.base") == "{palette.violet}"
    assert not session.can_redo and not session.dirty


def test_report_with_extra_tokens_does_not_change_the_edition(session: Session) -> None:
    trial = session.report({"color.accent.text": "{palette.violet_deep}"})
    assert not trial.valid
    assert session.report().valid and not session.dirty


# --- Cor de destaque -------------------------------------------------------------------


@pytest.mark.parametrize(("theme", "accent"), [("obsidiana", "violet"), ("brasa", "amber")])
def test_accent_is_the_palette_color_of_the_theme(tmp_path: Path, theme: str, accent: str) -> None:
    session = Session(THEMES, theme, tmp_path / "o.toml")
    assert appearance.current_accent(session) == accent
    tokens = session.report().tokens
    assert tokens is not None
    names = [c["name"] for c in appearance.accent_choices(tokens)]
    # Vivas, na ordem do matiz; fundos, bordas, textos e o violeta pastel ficam de fora.
    assert names[:3] == ["red", "orange", "amber" if theme == "brasa" else "yellow"]
    assert accent in names
    assert not {"ink", "graphite", "haze", "pearl", "violet_light", "muted"} & set(names)


def test_usable_accents_leave_out_colors_that_fail_contrast(session: Session) -> None:
    tokens = session.report().tokens
    assert tokens is not None
    choices = appearance.accent_choices(tokens)
    usable = [c["name"] for c in appearance.usable_accents(session, choices)]
    assert "violet_deep" in [c["name"] for c in choices]
    assert "violet_deep" not in usable, "3,84:1 no texto de acento, abaixo de 4,5:1"
    assert {"cyan", "violet", "green"} <= set(usable)


def test_accent_changes_follow_every_role_that_uses_it(session: Session) -> None:
    changes = appearance.accent_changes(session, "cyan")
    assert set(changes) == set(appearance.ACCENT_PATHS)
    assert changes["color.accent.deep"] == "mix({palette.cyan}, {palette.night}, 0.6)"
    assert changes["color.selection.background"] == "mix({palette.iron}, {palette.cyan}, 0.15)"
    assert appearance.accent_changes(session, "violet") == {}, "a mesma cor não muda nada"


def test_accent_changes_refuse_a_hand_edited_accent_and_bad_names(session: Session) -> None:
    with pytest.raises(EditorError):
        appearance.accent_changes(session, "cyan}, {palette.red")
    session.set("color.accent.base", "#123456")
    assert appearance.current_accent(session) is None
    assert appearance.usable_accents(session, [{"name": "cyan", "hex": "#8BE9FD"}]) == []
    with pytest.raises(EditorError):
        appearance.accent_changes(session, "cyan")


# --- Ponte ---------------------------------------------------------------------------------


def test_bridge_sets_an_accent_in_one_undo_and_refuses_illegible_ones(session: Session, tmp_path: Path) -> None:
    pytest.importorskip("PySide6")
    from matiz_editor.bridge import EditorBridge

    bridge = EditorBridge(session, REPO_ROOT / "src", tmp_path / "build", REPO_ROOT)
    received: list[tuple[str, bool]] = []
    bridge.message.connect(lambda text, error: received.append((text, error)))
    assert bridge.accent == "violet"
    assert "violet_deep" not in [c["name"] for c in bridge.accentChoices]

    assert bridge.setAccent("cyan")
    assert bridge.accent == "cyan" and len(session.changes()) == len(appearance.ACCENT_PATHS)
    bridge.undo()
    assert bridge.accent == "violet" and not bridge.dirty

    assert not bridge.setAccent("violet_deep")
    assert bridge.accent == "violet" and not bridge.canRedo and not bridge.dirty
    assert received[-1][1] is True and "ilegíveis" in received[-1][0]


def test_bridge_keeps_accent_choices_while_the_glass_level_moves(session: Session, tmp_path: Path) -> None:
    pytest.importorskip("PySide6")
    from matiz_editor.bridge import EditorBridge

    bridge = EditorBridge(session, REPO_ROOT / "src", tmp_path / "build", REPO_ROOT)
    first = bridge.accentChoices
    bridge.setValue("modes.glass.level", 0.2, True)
    assert bridge.accentChoices is first, "arrastar o Glass não refaz as contas"
    bridge.setAccent("cyan")
    assert bridge.accentChoices is not first


# --- App -------------------------------------------------------------------------------------

HOST = REPO_ROOT / "build-settings" / "qml" / "org" / "graphiteblue" / "settings" / "qmldir"


@pytest.mark.skipif(not HOST.is_file(), reason="módulo QML das Configurações não compilado (make settings)")
@pytest.mark.parametrize(
    "page",
    [
        "appearance",
        "wallpaper",
        "dock",
        "shortcuts",
        "editor",
        "apply",
        "input-devices",
        "sound",
        "network",
        "bluetooth",
        "display",
        "nightlight",
        "power",
        "notifications",
    ],
)
def test_app_opens_the_matiz_pages_without_qml_warnings(tmp_path: Path, page: str) -> None:
    pytest.importorskip("PySide6")
    shot = tmp_path / f"{page}.png"
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
        "PYTHONPATH": os.pathsep.join(str(REPO_ROOT / d) for d in ("generator", "scripts", "editor")),
        "HOME": str(tmp_path),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_CACHE_HOME": str(tmp_path / "cache"),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
    }
    theme = REPO_ROOT / "build" / "obsidiana" / "glass" / "matiz-settings" / "theme.json"
    done = subprocess.run(
        [sys.executable, "-m", "matiz_settings", "--theme-json", str(theme), "--page", page, "--screenshot", str(shot)],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
        check=False,
    )
    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert shot.is_file() and shot.stat().st_size > 10_000
    problems = [line for line in output.splitlines() if "qml" in line.lower() or "warning" in line.lower()]
    assert problems == [], "\n".join(problems)
    assert not (tmp_path / "config" / "matiz").exists(), "abrir não grava nada"
