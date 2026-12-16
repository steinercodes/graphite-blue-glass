"""Comandos `layout` do instalador e a volta dos painéis no uninstall e no restore.

Usa o HOME temporário e o KDE simulado de tests/fakes.py, cujo plasmashell grava
os painéis da memória ao parar: restaurar com o shell rodando não teria efeito.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from matiz_install import cli
from matiz_install.backup import list_backups, load_backup
from matiz_install.errors import InstallError
from matiz_install.installer import LAUNCHER_REASON, LAYOUT_CLEAR_ONLY, LAYOUT_FILES, dock_script, swap_launcher
from matiz_install.kde import Kde
from matiz_install.paths import Location
from matiz_install.state import STATE_FILE, load_state
from tests.fakes import APPLETSRC
from tests.test_installer import Harness

ORIGINAL_PANELS = (
    "[Containments][1]\nplugin=org.kde.panel\nlocation=bottom\n\n"
    "[Containments][1][Applets][2]\nplugin=org.kde.plasma.kickoff\n"
)
LAYOUT_SCRIPT = "plasma/look-and-feel/ObsidianaGlass/contents/layouts/org.kde.plasma.desktop-layout.js"


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    harness = Harness(user_env, built)
    (harness.roots.config / APPLETSRC).write_text(ORIGINAL_PANELS, encoding="utf-8")
    (harness.roots.config / "plasmashellrc").write_text("[PlasmaViews][Panel 1]\nfloating=1\n", encoding="utf-8")
    return harness


@pytest.fixture
def installed(h: Harness) -> Harness:
    assert h.installer.install("glass") == 0
    h.out.truncate(0)
    return h


def shell_events(h: Harness) -> list[str]:
    return [call[2] for call in h.runner.calls if call[0] == "systemctl" and call[2] in {"stop", "start", "restart"}]


class TestApply:
    def test_backs_up_panels_then_runs_the_installed_script(self, installed: Harness) -> None:
        h = installed
        assert h.installer.layout_apply() == 0
        state = load_state(h.roots)
        assert state is not None and state.layout is not None
        backup = load_backup(h.roots, state.layout)
        assert [entry.location for entry in backup.entries] == list(LAYOUT_FILES)
        assert backup.copy_of(backup.entries[0]).read_text(encoding="utf-8") == ORIGINAL_PANELS
        script = h.data(LAYOUT_SCRIPT).read_text(encoding="utf-8")
        # Primeiro só a limpeza da área de trabalho, depois o layout, em chamadas separadas.
        assert h.runner.scripts == [LAYOUT_CLEAR_ONLY + script, script]
        assert "graphite-blue-topbar" in (h.runner.panels() or "")
        assert shell_events(h) == []
        assert "graphite-blue-topbar" in h.runner.panels_file.read_text(encoding="utf-8")
        assert "tecla Meta" in h.out.getvalue()

    def test_dry_run_changes_nothing(self, installed: Harness) -> None:
        h = installed
        before = h.home()
        assert h.installer.layout_apply(dry_run=True) == 0
        assert h.home() == before
        assert h.runner.scripts == []

    def test_declined_confirmation_changes_nothing(self, installed: Harness) -> None:
        h = installed
        before = h.home()
        h.answers = [False]
        assert h.installer.layout_apply() == 1
        assert h.home() == before

    def test_reapplying_keeps_the_original_return_point(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        first = load_state(h.roots)
        assert first is not None
        count = len(list_backups(h.roots))
        assert h.installer.layout_apply() == 0
        again = load_state(h.roots)
        assert again is not None and again.layout == first.layout
        assert len(list_backups(h.roots)) == count
        assert len(h.runner.scripts) == 4, "duas passadas por aplicação"

    def test_reinstalling_keeps_the_return_point(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        first = load_state(h.roots)
        assert first is not None and first.layout is not None
        # Troca de modo grava arquivos de novo, como uma atualização do tema.
        assert h.installer.install("solid") == 0
        again = load_state(h.roots)
        assert again is not None and again.layout == first.layout
        assert h.installer.layout_revert() == 0

    def test_requires_the_global_theme_component(self, h: Harness) -> None:
        h.installer.install("glass", ["color-scheme", "plasma-theme", "konsole"])
        with pytest.raises(InstallError, match="--component global-theme"):
            h.installer.layout_apply()
        assert h.runner.scripts == []

    def test_requires_an_installation(self, h: Harness) -> None:
        with pytest.raises(InstallError, match="nenhum tema do Matiz está instalado"):
            h.installer.layout_apply()

    def test_refuses_without_the_shell_service(self, installed: Harness) -> None:
        h = installed
        h.runner.shell = False
        before = h.home()
        with pytest.raises(InstallError, match=r"plasma-plasmashell\.service"):
            h.installer.layout_apply()
        assert h.home() == before

    def test_refuses_an_edited_layout_script(self, installed: Harness) -> None:
        h = installed
        h.data(LAYOUT_SCRIPT).write_text("panels().forEach(function (p) { p.remove(); });\n", encoding="utf-8")
        with pytest.raises(InstallError, match="ausente ou editado"):
            h.installer.layout_apply()
        assert h.runner.scripts == []

    def test_locked_widgets_leave_no_return_point(self, installed: Harness) -> None:
        h = installed
        h.runner.locked = True
        with pytest.raises(InstallError, match=r"bloqueados\. Nada foi alterado"):
            h.installer.layout_apply()
        assert shell_events(h) == []
        state = load_state(h.roots)
        assert state is not None and state.layout is None
        assert h.runner.panels() == ORIGINAL_PANELS

    def test_refusal_after_the_clearing_pass_points_to_revert(
        self, installed: Harness, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        h = installed
        outputs = iter(["graphite-blue: área de trabalho limpa\n", "graphite-blue: erro: inesperado\n"])
        monkeypatch.setattr(Kde, "evaluate_script", lambda _kde, _script: next(outputs))
        with pytest.raises(InstallError, match="layout revert") as caught:
            h.installer.layout_apply()
        assert "Nada foi alterado" not in str(caught.value)
        state = load_state(h.roots)
        assert state is not None and state.layout is not None

    def test_unconfirmed_script_points_to_revert(self, installed: Harness) -> None:
        h = installed
        h.runner.script_output = ""
        with pytest.raises(InstallError, match="layout revert"):
            h.installer.layout_apply()
        state = load_state(h.roots)
        assert state is not None and state.layout is not None


class TestDock:
    def test_moves_the_dock(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        assert h.installer.layout_dock("left") == 0
        assert "location=left" in (h.runner.panels() or "")

    def test_requires_the_layout(self, installed: Harness) -> None:
        with pytest.raises(InstallError, match="layout apply"):
            installed.installer.layout_dock("left")

    def test_reports_a_missing_dock(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        h.runner.script_output = "graphite-blue: dock 0\n"
        with pytest.raises(InstallError, match="dock não encontrado"):
            h.installer.layout_dock("right")

    def test_script_only_accepts_known_positions(self) -> None:
        assert 'panel.location = "right";' in dock_script("right")
        with pytest.raises(InstallError):
            dock_script('top"; panels()[0].remove(); "')


# Barra com o Kickoff (layout aplicado antes do lançador próprio) e um Kickoff solto na área de
# trabalho, que não é da barra e fica como está.
KICKOFF_TOPBAR = (
    "[Containments][1]\nplugin=org.kde.plasma.folder\n\n"
    "[Containments][1][Applets][9]\nplugin=org.kde.plasma.kickoff\n\n"
    "[Containments][3]\nplugin=org.kde.panel\nlocation=top\n\n"
    "[Containments][3][Applets][4]\nimmutability=1\nplugin=org.kde.plasma.kickoff\n\n"
    "[Containments][3][Applets][4][Configuration][General]\nicon=graphite-blue\nmenuLabel=Aplicativos\n\n"
    "[Containments][3][Applets][4][Shortcuts]\nglobal=Alt+F1\n\n"
    "[Containments][3][Applets][5]\nplugin=org.graphiteblue.places\n\n"
    "[Containments][3][General]\nAppletOrder=4;5\n"
)


class TestSwapLauncher:
    def test_swaps_only_the_plugin_line_of_panel_kickoffs(self) -> None:
        text, swapped = swap_launcher(KICKOFF_TOPBAR)
        assert swapped == 1
        assert text == KICKOFF_TOPBAR.replace(
            "[Containments][3][Applets][4]\nimmutability=1\nplugin=org.kde.plasma.kickoff",
            "[Containments][3][Applets][4]\nimmutability=1\nplugin=org.graphiteblue.launcher",
        )

    def test_is_idempotent_and_keeps_line_endings(self) -> None:
        crlf = KICKOFF_TOPBAR.replace("\n", "\r\n")
        text, swapped = swap_launcher(crlf)
        assert swapped == 1 and "plugin=org.graphiteblue.launcher\r\n" in text
        assert swap_launcher(text) == (text, 0)

    def test_ignores_kickoffs_outside_panels(self) -> None:
        assert swap_launcher(ORIGINAL_PANELS.replace("org.kde.panel", "org.kde.plasma.folder")) == (
            ORIGINAL_PANELS.replace("org.kde.panel", "org.kde.plasma.folder"),
            0,
        )


class TestLauncher:
    @pytest.fixture
    def applied(self, installed: Harness) -> Harness:
        installed.installer.layout_apply()
        installed.runner.set_panels(KICKOFF_TOPBAR)
        installed.runner.calls.clear()
        installed.out.truncate(0)
        return installed

    def test_swaps_the_topbar_menu_with_the_shell_stopped(self, applied: Harness) -> None:
        h = applied
        assert h.installer.layout_launcher() == 0
        assert shell_events(h) == ["stop", "start"]
        assert h.runner.shell is True
        assert h.runner.panels() == swap_launcher(KICKOFF_TOPBAR)[0]
        assert "restore " in h.out.getvalue()

    def test_backs_up_the_panels_first(self, applied: Harness) -> None:
        h = applied
        h.installer.layout_launcher()
        state = load_state(h.roots)
        assert state is not None and state.layout is not None
        backup = load_backup(h.roots, state.backups[-1])
        assert backup.reason == LAUNCHER_REASON
        assert backup.copy_of(backup.entries[0]).read_text(encoding="utf-8") == KICKOFF_TOPBAR
        # O ponto de volta do layout não muda: `layout revert` ainda volta aos painéis originais.
        assert h.installer.layout_revert() == 0
        assert h.runner.panels() == ORIGINAL_PANELS

    def test_backup_has_what_the_shell_writes_when_it_stops(self, applied: Harness) -> None:
        """O Plasma grava os painéis da memória ao parar: o backup é feito depois disso."""
        h = applied
        stale = KICKOFF_TOPBAR.replace("AppletOrder=4;5", "AppletOrder=5;4")
        (h.roots.config / APPLETSRC).write_text(stale, encoding="utf-8")
        h.installer.layout_launcher()
        state = load_state(h.roots)
        assert state is not None
        backup = load_backup(h.roots, state.backups[-1])
        assert backup.copy_of(backup.entries[0]).read_text(encoding="utf-8") == KICKOFF_TOPBAR

    def test_restore_brings_the_menu_back(self, applied: Harness) -> None:
        h = applied
        h.installer.layout_launcher()
        state = load_state(h.roots)
        assert state is not None
        assert h.installer.restore(state.backups[-1]) == 0
        assert h.runner.panels() == KICKOFF_TOPBAR

    def test_nothing_to_swap_leaves_the_shell_alone(self, applied: Harness) -> None:
        h = applied
        h.runner.set_panels(swap_launcher(KICKOFF_TOPBAR)[0])
        backups = list_backups(h.roots)
        assert h.installer.layout_launcher() == 0
        assert shell_events(h) == []
        assert list_backups(h.roots) == backups
        assert "Nada a trocar" in h.out.getvalue()

    def test_dry_run_changes_nothing(self, applied: Harness) -> None:
        h = applied
        backups = list_backups(h.roots)
        assert h.installer.layout_launcher(dry_run=True) == 0
        assert shell_events(h) == [] and list_backups(h.roots) == backups
        assert h.runner.panels() == KICKOFF_TOPBAR

    def test_requires_the_layout(self, installed: Harness) -> None:
        with pytest.raises(InstallError, match="layout apply"):
            installed.installer.layout_launcher()

    def test_requires_the_installed_launcher(self, applied: Harness) -> None:
        h = applied
        (h.roots.data / "plasma/plasmoids/org.graphiteblue.launcher/metadata.json").unlink()
        with pytest.raises(InstallError, match="install"):
            h.installer.layout_launcher()
        assert shell_events(h) == []
        assert h.runner.panels() == KICKOFF_TOPBAR

    def test_shell_is_started_again_when_writing_fails(self, applied: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
        h = applied

        def broken(*_: object, **__: object) -> None:
            raise OSError("disco cheio")

        monkeypatch.setattr("matiz_install.installer.atomic_write", broken)
        with pytest.raises(OSError, match="disco cheio"):
            h.installer.layout_launcher()
        assert h.runner.shell is True
        assert shell_events(h) == ["stop", "start"]


class TestRevert:
    def test_restores_panels_with_the_shell_stopped(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        assert h.installer.layout_revert() == 0
        assert shell_events(h) == ["stop", "start"]
        assert h.runner.shell is True
        assert h.runner.panels() == ORIGINAL_PANELS
        state = load_state(h.roots)
        assert state is not None and state.layout is None
        assert "restore " in h.out.getvalue()

    def test_the_reverted_layout_can_be_restored(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        h.installer.layout_revert()
        state = load_state(h.roots)
        assert state is not None
        assert h.installer.restore(state.backups[-1]) == 0
        assert "graphite-blue-topbar" in (h.runner.panels() or "")

    def test_restoring_the_reverted_layout_brings_back_its_return_point(self, installed: Harness) -> None:
        """Depois de `layout revert` e `restore` do backup que ele fez, `layout revert` e `uninstall` ainda
        voltam aos painéis de antes do layout (o registro aponta de novo para o mesmo ponto de volta)."""
        h = installed
        h.installer.layout_apply()
        state = load_state(h.roots)
        assert state is not None and state.layout is not None
        original = state.layout
        h.installer.layout_revert()
        undone = load_state(h.roots)
        assert undone is not None and undone.layout is None
        h.installer.restore(undone.backups[-1])
        relinked = load_state(h.roots)
        assert relinked is not None and relinked.layout == original
        assert f"`layout revert` volta ao backup {original}" in h.out.getvalue()
        assert h.installer.layout_revert() == 0
        assert h.runner.panels() == ORIGINAL_PANELS
        h.installer.restore(load_state(h.roots).backups[-1])  # type: ignore[union-attr]
        assert h.installer.uninstall() == 0
        assert h.runner.panels() == ORIGINAL_PANELS

    def test_restoring_other_backups_does_not_touch_the_layout_record(self, installed: Harness) -> None:
        h = installed
        state = load_state(h.roots)
        assert state is not None and state.layout is None
        h.installer.restore(state.backups[0])
        after = load_state(h.roots)
        assert after is not None and after.layout is None

    def test_requires_an_applied_layout(self, installed: Harness) -> None:
        with pytest.raises(InstallError, match="nada a desfazer"):
            installed.installer.layout_revert()

    def test_shell_is_started_again_when_restoring_fails(
        self, installed: Harness, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        h = installed
        h.installer.layout_apply()

        def broken(*_: object) -> None:
            raise OSError("disco cheio")

        monkeypatch.setattr("matiz_install.installer.restore_entry", broken)
        with pytest.raises(OSError, match="disco cheio"):
            h.installer.layout_revert()
        assert h.runner.shell is True
        assert shell_events(h) == ["stop", "start"]


class TestUninstallAndRestore:
    def test_uninstall_restores_panels_and_theme(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        assert h.installer.uninstall() == 0
        assert h.runner.panels() == ORIGINAL_PANELS
        assert shell_events(h) == ["stop", "start"]
        assert h.active()[0] == "BreezeDark"
        assert not h.data(LAYOUT_SCRIPT).exists()
        assert load_state(h.roots) is None

    def test_restore_of_panel_files_restarts_the_shell(self, installed: Harness) -> None:
        h = installed
        h.installer.layout_apply()
        state = load_state(h.roots)
        assert state is not None and state.layout is not None
        assert h.installer.restore(state.layout) == 0
        assert h.runner.panels() == ORIGINAL_PANELS
        assert shell_events(h) == ["stop", "start"]

    def test_restore_without_panel_files_leaves_the_shell_alone(self, installed: Harness) -> None:
        h = installed
        state = load_state(h.roots)
        assert state is not None
        h.runner.calls.clear()
        h.installer.restore(state.backups[0])
        assert shell_events(h) == []


def test_records_without_layout_field_still_load(installed: Harness) -> None:
    h = installed
    path = h.roots.state / STATE_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["layout"]
    path.write_text(json.dumps(data), encoding="utf-8")
    state = load_state(h.roots)
    assert state is not None and state.layout is None


def test_cli_layout_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("layout", "apply", "--yes") == 0
    assert run("layout", "dock", "right", "--yes") == 0
    assert "location=right" in (h.runner.panels() or "")
    assert run("layout", "revert", "--dry-run") == 0
    assert run("layout", "revert") == 1
    assert "entrada não é um terminal" in err.getvalue()
    assert run("layout", "revert", "--yes") == 0
    with pytest.raises(SystemExit) as exc:
        run("layout", "dock", "top")
    assert exc.value.code == 2


def test_layout_files_are_in_every_backup() -> None:
    from matiz_install.backup import CONFIG_FILES

    assert {location.path for location in LAYOUT_FILES} <= set(CONFIG_FILES)
    assert all(location == Location("config", location.path) for location in LAYOUT_FILES)
