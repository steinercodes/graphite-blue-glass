"""Interface do editor: a ponte Python/QML e o aplicativo aberto offscreen.

Exigem PySide6 (dependência opcional do editor, ADR 0004); sem ele, o núcleo continua
testado em test_editor_session.py.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QEventLoop

from matiz_editor.app import default_build, default_overrides
from matiz_editor.bridge import SECTIONS, EditorBridge
from matiz_editor.session import Session
from tests.conftest import REPO_ROOT

THEMES = REPO_ROOT / "themes"
DEFAULTS = THEMES / "obsidiana" / "tokens.toml"
KIRIGAMI = Path("/usr/lib/qt6/qml/org/kde/kirigami")


@pytest.fixture
def bridge(tmp_path: Path) -> EditorBridge:
    session = Session(THEMES, "obsidiana", tmp_path / "overrides.toml")
    return EditorBridge(session, REPO_ROOT / "src", tmp_path / "build", REPO_ROOT)


def messages(bridge: EditorBridge) -> list[tuple[str, bool]]:
    received: list[tuple[str, bool]] = []
    bridge.message.connect(lambda text, error: received.append((text, error)))
    return received


def test_sections_and_fields_describe_every_editable_token(bridge: EditorBridge, tmp_path: Path) -> None:
    sections = bridge.sections
    assert [s["key"] for s in sections] == [key for key, _ in SECTIONS]
    assert all(s["count"] > 0 and s["changed"] == 0 for s in sections)
    field = bridge.field("decoration.button_size")
    assert field["kind"] == "choice" and "ButtonLarge" in field["options"]
    assert field["label"] == "button size"
    assert bridge.field("color.text.disabled")["resolved"].startswith("#")
    assert bridge.field("layout.dock.apps")["value"].count("\n") >= 1, "lista vira uma linha por item"
    assert "modes" not in {s["key"] for s in sections}, "o Glass tem página própria"
    token_sections = {f.section for f in Session(THEMES, "obsidiana", tmp_path / "novo.toml").fields()} - {"modes"}
    assert token_sections == {key for key, _ in SECTIONS}, "toda seção dos tokens aparece no editor"
    assert all(p.startswith("geometry.") for p in bridge.paths("geometry"))


def test_values_from_qml_are_converted_by_the_token_type(bridge: EditorBridge) -> None:
    changed: list[int] = []
    bridge.changed.connect(lambda: changed.append(1))
    bridge.setValue("geometry.radius_large", 14.0, False)  # SpinBox/QVariant entrega número
    bridge.setValue("layout.dock.apps", "preferred://browser\n\n  preferred://filemanager \n", False)
    bridge.setValue("modes.glass.level", 0.5049, True)
    overrides = bridge._session.overrides()
    assert overrides["geometry"]["radius_large"] == 14
    assert overrides["layout"]["dock"]["apps"] == ["preferred://browser", "preferred://filemanager"]
    assert overrides["modes"]["glass"]["level"] == 0.505
    assert len(changed) == 3 and bridge.canUndo and bridge.dirty
    assert next(s for s in bridge.sections if s["key"] == "geometry")["changed"] == 1


def test_invalid_value_is_shown_on_its_field_and_blocks_saving(bridge: EditorBridge, tmp_path: Path) -> None:
    received = messages(bridge)
    bridge.setValue("palette.violet", "roxo", False)
    assert not bridge.valid and bridge.issues
    assert bridge.field("palette.violet")["issue"]
    assert bridge.preview == {} and bridge.glassRange == []
    assert not bridge.save()
    assert received and received[-1][1] is True
    assert not (tmp_path / "overrides.toml").exists()


def wait_for_build(bridge: EditorBridge, seconds: float = 120) -> None:
    """O build roda numa thread; o resultado chega pela fila de eventos do Qt."""
    assert QCoreApplication.instance() or QCoreApplication([])
    deadline = time.monotonic() + seconds
    while bridge.busy:
        assert time.monotonic() < deadline, "o build não terminou"
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        time.sleep(0.01)


def test_save_and_build_report_what_they_did(bridge: EditorBridge, tmp_path: Path) -> None:
    received = messages(bridge)
    bridge.setValue("decoration.title_alignment", "AlignCenter", False)
    assert [c["path"] for c in bridge.changes] == ["decoration.title_alignment"]
    assert bridge.save()
    assert tomllib.loads((tmp_path / "overrides.toml").read_text(encoding="utf-8")) == {
        "decoration": {"title_alignment": "AlignCenter"}
    }
    assert not bridge.dirty
    assert bridge.build()
    assert bridge.busy and not bridge.build(), "um trabalho por vez"
    wait_for_build(bridge)
    assert "TitleAlignment=AlignCenter" in (tmp_path / "build/obsidiana/glass/installer/decoration.kconfig").read_text(
        "utf-8"
    )
    assert [error for _, error in received] == [False, False, False], "salvo, gerando, gerado"
    assert "página Aplicar" in received[-1][0]


def test_glass_range_and_preview(bridge: EditorBridge) -> None:
    assert bridge.glassRange == [0.0, 1.0]
    preview = bridge.preview
    assert preview["colors"]["color_surface_panel"].startswith("#")
    assert preview["opacity"]["solid"]["panel"] == 1.0
    assert 0 < preview["opacity"]["glass"]["panel"] < 1
    assert preview["values"]["geometry_radius_large"] == 12


def test_read_only_file_is_reported_and_edits_fail(tmp_path: Path) -> None:
    broken = tmp_path / "overrides.toml"
    broken.write_text("[geometry\n", encoding="utf-8")
    bridge = EditorBridge(Session(THEMES, "obsidiana", broken), REPO_ROOT / "src", tmp_path / "build", REPO_ROOT)
    received = messages(bridge)
    assert bridge.readOnly and str(broken) in bridge.readOnlyReason
    bridge.setValue("geometry.radius_large", 14, False)
    assert received[-1][1] is True and "somente leitura" in received[-1][0]
    assert broken.read_text(encoding="utf-8") == "[geometry\n"


def test_default_paths_follow_xdg(tmp_path: Path) -> None:
    """As personalizações ficam no perfil (decisão de 2026-12-15); o tema gerado, no cache."""
    home = {"HOME": str(tmp_path)}
    assert default_overrides(home, "brasa") == tmp_path / ".config/matiz/themes/brasa/overrides.toml"
    assert default_build(home) == tmp_path / ".cache/matiz/build"
    xdg = {**home, "XDG_CONFIG_HOME": str(tmp_path / "cfg"), "XDG_CACHE_HOME": str(tmp_path / "cache")}
    assert default_overrides(xdg, "brasa") == tmp_path / "cfg/matiz/themes/brasa/overrides.toml"
    assert default_build(xdg) == tmp_path / "cache/matiz/build"
    relative = {**home, "XDG_CONFIG_HOME": "relativo", "XDG_CACHE_HOME": "relativo"}
    assert default_overrides(relative, "brasa").is_relative_to(tmp_path / ".config"), (
        "o XDG manda ignorar caminho relativo"
    )
    assert default_build(relative).is_relative_to(tmp_path / ".cache")


@pytest.mark.skipif(not KIRIGAMI.is_dir(), reason="Kirigami não instalado")
@pytest.mark.parametrize("page", ["palette", "decoration", "dolphin", "layout", "glass", "contrast", "apply"])
def test_app_opens_every_page_without_qml_warnings(tmp_path: Path, page: str) -> None:
    shot = tmp_path / f"{page}.png"
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
        "PYTHONPATH": os.pathsep.join(str(REPO_ROOT / d) for d in ("generator", "scripts", "editor")),
        "HOME": str(tmp_path),
    }
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "matiz_editor",
            "--overrides",
            str(tmp_path / "o.toml"),
            "--page",
            page,
            "--screenshot",
            str(shot),
        ],
        capture_output=True,
        text=True,
        timeout=90,
        env=env,
        check=False,
    )
    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert shot.is_file() and shot.stat().st_size > 10_000
    problems = [line for line in output.splitlines() if "qml" in line.lower() or "warning" in line.lower()]
    assert problems == [], "\n".join(problems)
    assert not (tmp_path / "o.toml").exists(), "abrir não grava nada"


def test_contrast_failures_come_first(bridge: EditorBridge) -> None:
    assert all(check["passed"] for check in bridge.checks)
    bridge.setValue("palette.pearl", "#5A5C66", False)
    checks = bridge.checks
    failing = [check for check in checks if not check["passed"]]
    assert failing and checks[: len(failing)] == failing
    assert failing[0]["grade"] == "falha" and failing[0]["foreground"] == "#5A5C66"


def test_another_theme_opens_with_its_own_overrides(tmp_path: Path) -> None:
    def overrides_for(theme: str) -> Path:
        return tmp_path / theme / "overrides.toml"

    session = Session(THEMES, "obsidiana", overrides_for("obsidiana"))
    bridge = EditorBridge(session, REPO_ROOT / "src", tmp_path / "build", REPO_ROOT, overrides_for=overrides_for)
    received = messages(bridge)
    switched: list[bool] = []
    bridge.themeSwitched.connect(lambda: switched.append(True))
    assert [t["slug"] for t in bridge.themes] == ["brasa", "obsidiana"]
    assert {t["name"] for t in bridge.themes} == {"Brasa", "Obsidiana"}
    assert bridge.canSwitchTheme and bridge.themeName == "Obsidiana"

    bridge.setValue("geometry.radius_large", 14, False)
    assert not bridge.selectTheme("brasa"), "alterações não salvas se perderiam"
    assert "Salve ou desfaça" in received[-1][0] and bridge.theme == "obsidiana"
    bridge.undo()

    assert bridge.selectTheme("brasa")
    assert bridge.theme == "brasa" and bridge.themeName == "Brasa" and switched == [True]
    assert bridge.field("palette.amber")["value"] == "#FFB454", "a paleta do tema derivado aparece inteira"
    assert bridge.field("color.accent.base")["resolved"] == "#FFB454"
    bridge.setValue("geometry.radius_large", 14, False)
    assert bridge.save()
    assert overrides_for("brasa").is_file() and not overrides_for("obsidiana").exists()

    assert bridge.selectTheme("obsidiana")
    assert bridge.field("geometry.radius_large")["changed"] is False, "a sobreposição do Brasa é só dele"


def test_a_hand_picked_overrides_file_keeps_its_theme(bridge: EditorBridge) -> None:
    received = messages(bridge)
    assert not bridge.canSwitchTheme
    assert not bridge.selectTheme("brasa")
    assert "--overrides" in received[-1][0] and bridge.theme == "obsidiana"


def test_an_invalid_theme_is_listed_and_refused_with_its_error(tmp_path: Path) -> None:
    import shutil

    themes_dir = tmp_path / "themes"
    shutil.copytree(THEMES, themes_dir)
    (themes_dir / "ruim").mkdir()
    (themes_dir / "ruim" / "tokens.toml").write_text('[meta]\nextends = "sumido"\n', encoding="utf-8")
    session = Session(themes_dir, "obsidiana", tmp_path / "obsidiana.toml")
    bridge = EditorBridge(
        session, REPO_ROOT / "src", tmp_path / "build", REPO_ROOT, overrides_for=lambda t: tmp_path / f"{t}.toml"
    )
    received = messages(bridge)
    assert {"slug": "ruim", "name": "ruim (inválido)"} in bridge.themes
    assert not bridge.selectTheme("ruim")
    assert received[-1][1] is True and "sumido" in received[-1][0] and bridge.theme == "obsidiana"
