"""Instalador de ponta a ponta, sobre um HOME temporário e um KDE simulado (tests/fakes.py)."""

from __future__ import annotations

import io
import json
import shutil
from pathlib import Path

import pytest

from matiz import build
from matiz.tokens import load_tokens
from matiz_install import cli
from matiz_install import installer as installer_module
from matiz_install.backup import list_backups, load_backup
from matiz_install.errors import InstallError
from matiz_install.installer import Installer
from matiz_install.kde import Kde
from matiz_install.paths import Location, Roots
from matiz_install.state import IN_PROGRESS, INSTALLED, load_state
from tests.conftest import ORIGINAL_KDEGLOBALS, SRC_DIR, TOKENS_FILE, USER_SCHEME, next_wallpaper, snapshot
from tests.fakes import FakeRunner, read_ini

GLASS_SCHEME = "color-schemes/ObsidianaGlass.colors"
PROFILE = "konsole/Obsidiana.profile"
VITRAL = "vitral/theme.json"


class Harness:
    def __init__(self, env: dict[str, str], build_dir: Path) -> None:
        self.env = env
        self.roots = Roots.from_env(env)
        self.runner = FakeRunner(self.roots)
        if "XDG_DATA_DIRS" in env:
            self.runner.desktops[1]["image"] = next_wallpaper(env)
        self.out = io.StringIO()
        self.build_dir = build_dir
        self.answers: list[bool] = []

    def confirm(self, question: str) -> bool:
        return self.answers.pop(0) if self.answers else True

    @property
    def installer(self) -> Installer:
        return Installer(self.roots, Kde(self.runner), self.build_dir, self.out, self.confirm, self.env)

    def active(self) -> tuple[str | None, str | None, str | None]:
        value = self.runner.value
        return (
            value("kdeglobals", "General", "ColorScheme"),
            value("plasmarc", "Theme", "name"),
            value("konsolerc", "Desktop Entry", "DefaultProfile"),
        )

    def data(self, path: str) -> Path:
        return self.roots.data / path

    def home(self) -> dict[str, bytes | None]:
        """Tudo no HOME, exceto a trava do instalador (arquivo vazio em ~/.local/state)."""
        lock = {".local/state", ".local/state/graphite-blue-glass", ".local/state/graphite-blue-glass/lock"}
        return {k: v for k, v in snapshot(Path(self.env["HOME"])).items() if k not in lock}


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    return Harness(user_env, built)


def build_variant(tmp_path: Path, level: float) -> Path:
    """Outro build com um nível Glass diferente, como o editor produziria."""
    out = tmp_path / f"build-{level}"
    tokens = load_tokens(TOKENS_FILE).with_glass_level(level)
    build.write(build.plan_themes({"obsidiana": tokens}, SRC_DIR), out, tmp_path)
    return out


class TestInstall:
    def test_first_install_backs_up_installs_and_applies(self, h: Harness) -> None:
        assert h.installer.install("glass") == 0
        assert h.active() == ("ObsidianaGlass", "ObsidianaGlass", "Obsidiana.profile")
        assert h.data(GLASS_SCHEME).is_file()
        assert h.data("color-schemes/ObsidianaSolid.colors").is_file()
        assert h.data("plasma/desktoptheme/ObsidianaGlass/translucent/widgets/panel-background.svg").is_file()
        assert b"ColorScheme=ObsidianaGlass" in h.data(PROFILE).read_bytes()
        state = load_state(h.roots)
        assert state is not None and state.status == INSTALLED and state.mode == "glass"
        assert (state.previous.color_scheme, state.previous.desktop_theme, state.previous.konsole_profile) == (
            "BreezeDark",
            "default",
            None,
        )
        [(backup_id, made)] = list_backups(h.roots)
        assert state.backups == [backup_id]
        assert not isinstance(made, InstallError)
        entry = made.entry(Location("config", "kdeglobals"))
        assert entry is not None and made.copy_of(entry).read_text(encoding="utf-8") == ORIGINAL_KDEGLOBALS
        # Este HOME não tinha ~/.local/share/plasma; color-schemes/ já existia e não é do instalador.
        assert {"plasma", "plasma/desktoptheme", "konsole"} <= set(state.created_dirs)
        assert "color-schemes" not in state.created_dirs

    def test_second_install_does_nothing(self, h: Harness) -> None:
        h.installer.install("glass")
        before, calls = h.home(), len(h.runner.applied)
        assert h.installer.install("glass") == 0
        assert "Nada a fazer" in h.out.getvalue()
        assert h.home() == before and len(h.runner.applied) == calls

    def test_dry_run_and_cancel_change_nothing(self, h: Harness) -> None:
        before = h.home()
        assert h.installer.install("glass", dry_run=True) == 0
        h.answers = [False]
        assert h.installer.install("glass") == 1
        assert h.home() == before
        assert h.runner.applied == []

    def test_refuses_theme_applied_by_hand(self, h: Harness) -> None:
        shutil.copy(h.build_dir / "obsidiana" / "glass" / GLASS_SCHEME, h.data(GLASS_SCHEME))
        h.runner.run(["plasma-apply-colorscheme", "ObsidianaGlass"])
        before = h.home()
        with pytest.raises(InstallError, match="não foi instalado por este instalador"):
            h.installer.install("glass")
        assert h.home() == before

    def test_preexisting_file_needs_consent_and_returns_on_uninstall(self, h: Harness) -> None:
        h.data("konsole").mkdir()
        h.data(PROFILE).write_text("[General]\nName=Meu\n", encoding="utf-8")
        before = h.home()
        with pytest.raises(InstallError, match="--replace-existing"):
            h.installer.install("glass")
        assert h.home() == before
        assert h.installer.install("glass", replace_existing=True) == 0
        assert b"ObsidianaGlass" in h.data(PROFILE).read_bytes()
        assert h.installer.uninstall() == 0
        assert h.data(PROFILE).read_text(encoding="utf-8") == "[General]\nName=Meu\n"
        assert h.data("konsole").is_dir()

    def test_identical_preexisting_file_is_kept_on_uninstall(self, h: Harness) -> None:
        h.data("konsole").mkdir()
        shutil.copy(h.build_dir / "obsidiana" / "glass" / PROFILE, h.data(PROFILE))
        h.installer.install("glass")
        h.installer.uninstall()
        assert h.data(PROFILE).read_bytes() == (h.build_dir / "obsidiana" / "glass" / PROFILE).read_bytes()

    def test_edited_installed_file_needs_force(self, h: Harness, tmp_path: Path) -> None:
        h.installer.install("glass")
        h.data(GLASS_SCHEME).write_text("editado", encoding="utf-8")
        h.build_dir = build_variant(tmp_path, 0.9)
        with pytest.raises(InstallError, match="--force"):
            h.installer.install("glass")
        assert h.data(GLASS_SCHEME).read_text(encoding="utf-8") == "editado"
        assert h.installer.install("glass", force=True) == 0
        state = load_state(h.roots)
        assert state is not None and len(state.backups) == 2
        saved = load_backup(h.roots, state.backups[-1])
        entry = saved.entry(Location("data", GLASS_SCHEME))
        assert entry is not None and saved.copy_of(entry).read_text(encoding="utf-8") == "editado"

    def test_mode_switch_applies_other_names_without_backup(self, h: Harness) -> None:
        h.installer.install("glass")
        assert h.installer.set_mode("solid") == 0
        assert h.active() == ("ObsidianaSolid", "ObsidianaSolid", "Obsidiana.profile")
        assert b"ColorScheme=ObsidianaSolid" in h.data(PROFILE).read_bytes()
        state = load_state(h.roots)
        assert state is not None and state.mode == "solid" and len(state.backups) == 1

    def test_vitral_theme_follows_the_mode(self, h: Harness) -> None:
        """O tema do Vitral fica em $XDG_DATA_HOME/vitral/theme.json, onde o app procura, no modo ativo."""
        h.installer.install("glass")
        assert json.loads(h.data(VITRAL).read_bytes())["mode"] == "glass"
        assert h.installer.set_mode("solid") == 0
        assert h.data(VITRAL).read_bytes() == (h.build_dir / "obsidiana" / "solid" / VITRAL).read_bytes()
        assert json.loads(h.data(VITRAL).read_bytes())["mode"] == "solid"

    def test_new_glass_level_is_reapplied_through_the_other_mode(self, h: Harness, tmp_path: Path) -> None:
        h.installer.install("glass")
        h.build_dir = build_variant(tmp_path, 1.0)
        h.runner.calls.clear()
        assert h.installer.install("glass") == 0
        assert ["plasma-apply-desktoptheme", "ObsidianaSolid"] in h.runner.calls
        assert h.runner.calls.index(["plasma-apply-desktoptheme", "ObsidianaSolid"]) < h.runner.calls.index(
            ["plasma-apply-desktoptheme", "ObsidianaGlass"]
        )
        assert h.active()[1] == "ObsidianaGlass"
        expected = h.build_dir / "obsidiana/glass/plasma/desktoptheme/ObsidianaGlass/translucent/dialogs/background.svg"
        installed = h.data("plasma/desktoptheme/ObsidianaGlass/translucent/dialogs/background.svg")
        assert installed.read_bytes() == expected.read_bytes()

    def test_components_can_be_added_but_not_dropped(self, h: Harness) -> None:
        h.installer.install("glass", ["color-scheme"])
        assert h.active() == ("ObsidianaGlass", None, None)
        assert not h.data("plasma").exists()
        with pytest.raises(InstallError, match="uninstall"):
            h.installer.install("glass", ["konsole"])
        assert h.installer.install("glass", ["color-scheme", "konsole"]) == 0
        assert h.active()[2] == "Obsidiana.profile"

    def test_failed_session_apply_keeps_a_consistent_record(self, h: Harness) -> None:
        h.runner.failing.add("plasma-apply-desktoptheme")
        with pytest.raises(InstallError, match="aplicação na sessão falhou"):
            h.installer.install("glass")
        state = load_state(h.roots)
        assert state is not None and state.status == INSTALLED
        h.runner.failing.clear()
        assert h.installer.install("glass") == 0
        assert h.active()[1] == "ObsidianaGlass"

    def test_interrupted_install_is_completed_by_the_next_run(
        self, h: Harness, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real = installer_module.atomic_write
        count = {"n": 0}

        def flaky(path: Path, data: bytes, mode: int = 0o644) -> None:
            if path.parent.name != "graphite-blue-glass":
                count["n"] += 1
                if count["n"] == 10:
                    raise OSError("disco cheio (simulado)")
            real(path, data, mode)

        monkeypatch.setattr(installer_module, "atomic_write", flaky)
        with pytest.raises(OSError, match="disco cheio"):
            h.installer.install("glass")
        state = load_state(h.roots)
        assert state is not None and state.status == IN_PROGRESS
        monkeypatch.setattr(installer_module, "atomic_write", real)
        assert h.installer.install("glass") == 0
        assert h.installer.uninstall() == 0
        assert not h.data("plasma").exists() and not h.data("konsole").exists()

    def test_stale_installed_file_is_removed(self, h: Harness) -> None:
        h.installer.install("glass")
        state_file = h.roots.state / "installed.json"
        data = json.loads(state_file.read_text(encoding="utf-8"))
        stale = h.data("color-schemes/ObsidianaAntigo.colors")
        stale.write_text("antigo", encoding="utf-8")
        from matiz_install.backup import sha256

        data["files"]["color-schemes/ObsidianaAntigo.colors"] = sha256(b"antigo")
        state_file.write_text(json.dumps(data), encoding="utf-8")
        assert h.installer.install("glass") == 0
        assert not stale.exists()

    def test_symlinked_config_stops_before_any_change(self, h: Harness, tmp_path: Path) -> None:
        dotfile = tmp_path / "dotfiles-konsolerc"
        dotfile.write_text("[Desktop Entry]\n", encoding="utf-8")
        (h.roots.config / "konsolerc").symlink_to(dotfile)
        with pytest.raises(InstallError, match="link simbólico"):
            h.installer.install("glass")
        assert not h.data("plasma").exists() and load_state(h.roots) is None


class TestUninstall:
    def test_returns_to_previous_state(self, h: Harness) -> None:
        h.installer.install("glass")
        assert h.installer.uninstall() == 0
        assert h.active() == ("BreezeDark", "default", None)
        assert not h.data("plasma").exists() and not h.data("konsole").exists()
        assert not h.data(GLASS_SCHEME).exists()
        assert h.data("color-schemes/Meu.colors").read_text(encoding="utf-8") == USER_SCHEME
        assert load_state(h.roots) is None
        assert len(list_backups(h.roots)) == 1
        with pytest.raises(InstallError, match="nenhum tema do Matiz está instalado"):
            h.installer.uninstall()

    def test_keeps_files_edited_after_install(self, h: Harness) -> None:
        h.installer.install("glass")
        h.data(PROFILE).write_text("[General]\nName=Editado\n", encoding="utf-8")
        h.installer.uninstall()
        assert h.data(PROFILE).read_text(encoding="utf-8") == "[General]\nName=Editado\n"
        assert "editado depois da instalação" in h.out.getvalue()

    def test_restores_previous_konsole_profile(self, h: Harness) -> None:
        h.runner.run(
            [
                "kwriteconfig6",
                "--file",
                "konsolerc",
                "--group",
                "Desktop Entry",
                "--key",
                "DefaultProfile",
                "--",
                "Meu.profile",
            ]
        )
        profile = h.roots.data / "konsole" / "Meu.profile"
        profile.parent.mkdir(parents=True)
        profile.write_text("[General]\nName=Meu\n", encoding="utf-8")
        h.installer.install("glass")
        h.installer.uninstall()
        assert h.active()[2] == "Meu.profile"

    def test_without_previous_color_scheme_needs_force(self, h: Harness) -> None:
        (h.roots.config / "kdeglobals").write_text("[Colors:Window]\nBackgroundNormal=1,2,3\n", encoding="utf-8")
        h.installer.install("glass")
        with pytest.raises(InstallError, match="não há esquema de cores anterior"):
            h.installer.uninstall()
        assert h.data(GLASS_SCHEME).exists()
        assert h.installer.uninstall(force=True) == 0
        assert not h.data(GLASS_SCHEME).exists()

    def test_failed_revert_removes_nothing(self, h: Harness) -> None:
        h.installer.install("glass")
        h.runner.failing.add("plasma-apply-colorscheme")
        with pytest.raises(InstallError, match="Nenhum arquivo foi removido"):
            h.installer.uninstall()
        assert h.data(GLASS_SCHEME).exists() and load_state(h.roots) is not None


class TestRestore:
    def test_restore_returns_files_and_session_and_can_be_undone(self, h: Harness) -> None:
        h.installer.install("glass")
        installed_kdeglobals = (h.roots.config / "kdeglobals").read_bytes()
        [(first, _)] = list_backups(h.roots)
        assert h.installer.restore(first) == 0
        assert (h.roots.config / "kdeglobals").read_text(encoding="utf-8") == ORIGINAL_KDEGLOBALS
        assert not (h.roots.config / "plasmarc").exists()
        assert ["plasma-apply-colorscheme", "BreezeDark"] in h.runner.calls
        assert ["plasma-apply-desktoptheme", "default"] in h.runner.calls
        undo = [backup_id for backup_id, _ in list_backups(h.roots)][-1]
        assert h.installer.restore(undo) == 0
        assert (h.roots.config / "kdeglobals").read_bytes() == installed_kdeglobals

    def test_nothing_to_restore(self, h: Harness) -> None:
        h.installer.backup()
        assert h.installer.restore() == 0
        assert "Nada a restaurar" in h.out.getvalue()

    def test_corrupted_backup_is_refused_before_any_change(self, h: Harness) -> None:
        h.installer.install("glass")
        [(first, made)] = list_backups(h.roots)
        assert not isinstance(made, InstallError)
        (made.directory / "config" / "kdeglobals").write_text("x", encoding="utf-8")
        before = h.home()
        with pytest.raises(InstallError, match="corrompida"):
            h.installer.restore(first)
        assert h.home() == before

    def test_no_backup_at_all(self, h: Harness) -> None:
        with pytest.raises(InstallError, match="nenhum backup válido"):
            h.installer.restore()


def run_cli(h: Harness, *args: str, stdin: io.TextIOBase | None = None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(
        ["--build", str(h.build_dir), *args],
        out=out,
        err=err,
        stdin=stdin or io.StringIO(""),  # type: ignore[arg-type]
        env=h.env,
        runner=h.runner,
    )
    return code, out.getvalue(), err.getvalue()


class Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


class TestCli:
    def test_needs_confirmation_outside_a_terminal(self, h: Harness) -> None:
        before = h.home()
        code, _, err = run_cli(h, "install")
        assert code == 1 and "--yes" in err
        assert h.home() == before

    def test_terminal_answer_no_cancels(self, h: Harness) -> None:
        code, out, _ = run_cli(h, "install", stdin=Tty("n\n"))
        assert code == 1 and "Cancelado" in out
        assert load_state(h.roots) is None

    def test_status_json_for_the_editor(self, h: Harness) -> None:
        code, out, _ = run_cli(h, "status", "--json")
        assert code == 0
        assert json.loads(out) == {
            "installed": False,
            "theme": None,
            "status": None,
            "mode": None,
            "components": [],
            "applied": dict.fromkeys(
                ["layout", "fonts", "wallpaper", "cursors", "decoration", "dolphin", "style", "vitral", "splash"], False
            ),
            "backups": 0,
        }
        assert run_cli(h, "install", "--mode", "solid", "--yes")[0] == 0
        data = json.loads(run_cli(h, "status", "--json")[1])
        assert data["installed"] and data["mode"] == "solid" and data["status"] == "instalado"
        assert data["theme"] == "obsidiana"
        assert data["backups"] == 1 and "color-scheme" in data["components"]
        assert not any(data["applied"].values())

    def test_full_cycle(self, h: Harness) -> None:
        assert run_cli(h, "install", "--yes")[0] == 0
        code, out, _ = run_cli(h, "status")
        assert code == 0 and "instalado, modo glass" in out
        assert run_cli(h, "mode", "solid", "-y")[0] == 0
        assert run_cli(h, "backup")[0] == 0
        code, out, _ = run_cli(h, "backup", "--list")
        assert code == 0 and "backup manual" in out and "antes da instalação" in out
        assert run_cli(h, "uninstall", "--yes")[0] == 0
        assert h.active() == ("BreezeDark", "default", None)

    def test_doctor_reports_problems(self, h: Harness) -> None:
        code, out, _ = run_cli(h, "doctor")
        assert code == 0 and "[ok] Plasma 6.8.4" in out and "[ok] blur do KWin ativo" in out
        h.runner.tools.discard("plasma-apply-desktoptheme")
        h.runner.blur = "false"
        code, out, _ = run_cli(h, "doctor")
        assert code == 1
        assert "[erro] plasma-apply-desktoptheme: ausente" in out and "[aviso] blur do KWin desligado" in out
        assert not (h.roots.state).exists()

    def test_doctor_with_missing_build(self, h: Harness, tmp_path: Path) -> None:
        h.build_dir = tmp_path / "vazio"
        code, out, _ = run_cli(h, "doctor")
        assert code == 1 and "make build" in out

    def test_missing_tools_refuse_install(self, h: Harness) -> None:
        h.runner.tools.discard("kwriteconfig6")
        code, _, err = run_cli(h, "install", "--yes")
        assert code == 1 and "kwriteconfig6" in err
        assert not h.data("plasma").exists()


def test_fake_ini_roundtrip_matches_real_format(tmp_path: Path) -> None:
    """Garante que o KDE simulado lê o formato que o gerador escreve."""
    path = tmp_path / "x"
    path.write_text("# c\n[General]\nColorScheme=A\n[Theme]\nname=b\n", encoding="utf-8")
    assert read_ini(path) == {"General": {"ColorScheme": "A"}, "Theme": {"name": "b"}}
