"""Peças do instalador: pastas XDG, backups, registro de instalação e leitura do build."""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path

import pytest

from matiz import build
from matiz.tokens import Tokens
from matiz_install import backup as bk
from matiz_install.artifacts import build_themes, load_artifacts
from matiz_install.errors import InstallError
from matiz_install.paths import Location, Roots
from matiz_install.state import IN_PROGRESS, INSTALLED, Previous, State, load_state, locked, save_state
from tests.conftest import REPO_ROOT, SRC_DIR, fake_raster, fake_xcursors


def roots_for(env: dict[str, str]) -> Roots:
    return Roots.from_env(env)


class TestRoots:
    def test_defaults_follow_xdg(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        home = Path(user_env["HOME"]).resolve()
        assert roots.config == home / ".config"
        assert roots.data == home / ".local/share"
        assert roots.state == home / ".local/state/graphite-blue-glass"

    def test_absolute_xdg_is_used_and_relative_is_ignored(self, user_env: dict[str, str], tmp_path: Path) -> None:
        env = {**user_env, "XDG_CONFIG_HOME": str(tmp_path / "cfg"), "XDG_DATA_HOME": "relativo"}
        roots = roots_for(env)
        assert roots.config == (tmp_path / "cfg").resolve()
        assert roots.data == Path(user_env["HOME"]).resolve() / ".local/share"

    @pytest.mark.parametrize("home", ["", "relativo", "/nao/existe"])
    def test_invalid_home_is_refused(self, home: str) -> None:
        with pytest.raises(InstallError, match="HOME"):
            Roots.from_env({"HOME": home})

    def test_locate_refuses_traversal_symlinks_and_directories(self, user_env: dict[str, str], tmp_path: Path) -> None:
        roots = roots_for(user_env)
        with pytest.raises(InstallError):
            roots.locate(Location("config", "../fora"))
        outside = tmp_path / "dotfiles-kdeglobals"
        outside.write_text("x", encoding="utf-8")
        (roots.config / "plasmarc").symlink_to(outside)
        with pytest.raises(InstallError, match="link simbólico"):
            roots.locate(Location("config", "plasmarc"))
        (roots.config / "pasta").mkdir()
        with pytest.raises(InstallError, match="não é um arquivo comum"):
            roots.locate(Location("config", "pasta"))
        with pytest.raises(InstallError, match="raiz desconhecida"):
            roots.locate(Location("etc", "passwd"))


class TestBackup:
    def test_roundtrip_keeps_content_mode_and_absence(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        (roots.config / "kdeglobals").chmod(0o600)
        made = bk.create_backup(roots, bk.config_locations(), "teste")
        assert stat.S_IMODE(made.directory.stat().st_mode) == 0o700
        entry = made.entry(Location("config", "kdeglobals"))
        assert entry is not None and entry.present and entry.mode == 0o600
        assert stat.S_IMODE(made.copy_of(entry).stat().st_mode) == 0o600
        absent = made.entry(Location("config", "plasmarc"))
        assert absent is not None and not absent.present
        assert [backup_id for backup_id, _ in bk.list_backups(roots)] == [made.id]

    def test_restore_entry_rewrites_and_removes(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        made = bk.create_backup(roots, bk.config_locations(), "teste")
        kdeglobals = roots.config / "kdeglobals"
        original = kdeglobals.read_bytes()
        kdeglobals.write_text("alterado", encoding="utf-8")
        (roots.config / "plasmarc").write_text("[Theme]\nname=x\n", encoding="utf-8")
        for entry in made.entries:
            if not bk.current_matches(roots, entry):
                bk.restore_entry(roots, made, entry)
        assert kdeglobals.read_bytes() == original
        assert not (roots.config / "plasmarc").exists()
        assert all(bk.current_matches(roots, entry) for entry in made.entries)

    def test_corrupted_copy_is_refused(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        made = bk.create_backup(roots, bk.config_locations(), "teste")
        entry = made.entry(Location("config", "kdeglobals"))
        assert entry is not None
        made.copy_of(entry).write_text("corrompido", encoding="utf-8")
        with pytest.raises(InstallError, match="corrompida"):
            bk.load_backup(roots, made.id)
        [(backup_id, item)] = bk.list_backups(roots)
        assert backup_id == made.id and isinstance(item, InstallError)

    def test_tampered_index_paths_are_refused(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        made = bk.create_backup(roots, [Location("config", "kdeglobals")], "teste")
        index = made.directory / bk.INDEX
        data = json.loads(index.read_text(encoding="utf-8"))
        data["entries"][0]["path"] = "../../.bashrc"
        index.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(InstallError):
            bk.load_backup(roots, made.id)

    def test_failed_backup_leaves_nothing(self, user_env: dict[str, str], tmp_path: Path) -> None:
        roots = roots_for(user_env)
        target = tmp_path / "fora"
        target.write_text("x", encoding="utf-8")
        (roots.config / "plasmarc").symlink_to(target)
        with pytest.raises(InstallError, match="link simbólico"):
            bk.create_backup(roots, bk.config_locations(), "teste")
        assert list(bk.backups_dir(roots).iterdir()) == []

    def test_backups_in_the_same_instant_keep_creation_order(self, user_env: dict[str, str]) -> None:
        from datetime import UTC, datetime

        roots = roots_for(user_env)
        instant = datetime(2026, 12, 15, 10, 0, 0, tzinfo=UTC)
        made = [bk.create_backup(roots, [Location("config", "kdeglobals")], f"n{i}", now=instant) for i in range(3)]
        assert [backup_id for backup_id, _ in bk.list_backups(roots)] == [m.id for m in made]
        assert len({m.id for m in made}) == 3

    def test_invalid_id_is_refused(self, user_env: dict[str, str]) -> None:
        with pytest.raises(InstallError, match="identificador"):
            bk.load_backup(roots_for(user_env), "../x")


class TestState:
    def test_roundtrip(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        state = State(IN_PROGRESS, "glass", ["konsole"], Previous(None, "default", None), files={"a": "b"})
        save_state(roots, state)
        assert load_state(roots) == state
        assert stat.S_IMODE((roots.state / "installed.json").stat().st_mode) == 0o600

    @pytest.mark.parametrize(
        "text",
        ["{", '{"schema": 99}', '{"schema": 1, "status": "instalado", "mode": "neon"}'],
    )
    def test_invalid_state_is_refused(self, user_env: dict[str, str], text: str) -> None:
        roots = roots_for(user_env)
        roots.state.mkdir(parents=True)
        (roots.state / "installed.json").write_text(text, encoding="utf-8")
        with pytest.raises(InstallError, match="registro inválido"):
            load_state(roots)

    def test_unknown_fields_are_refused_instead_of_dropped(self, user_env: dict[str, str]) -> None:
        """Um campo de uma versão mais nova (ou de um commit posterior) não some na próxima gravação."""
        roots = roots_for(user_env)
        save_state(roots, State(INSTALLED, "glass", ["konsole"], Previous(None, "default", None)))
        path = roots.state / "installed.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema"] == 2
        data["sddm"] = {"x": None}
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(InstallError, match="campos desconhecidos: sddm"):
            load_state(roots)

    def test_records_of_schema_1_are_still_read(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        state = State(INSTALLED, "glass", ["konsole"], Previous(None, "default", None), vitral={"a/b/c": None})
        save_state(roots, state)
        path = roots.state / "installed.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["schema"] = 1
        path.write_text(json.dumps(data), encoding="utf-8")
        assert load_state(roots) == state

    def test_lock_refuses_a_second_operation(self, user_env: dict[str, str]) -> None:
        roots = roots_for(user_env)
        with locked(roots), pytest.raises(InstallError, match="em andamento"), locked(roots):
            pass


class TestArtifacts:
    def test_names_and_desired_files(self, built: Path) -> None:
        artifacts = load_artifacts(built, "obsidiana")
        assert artifacts.names["glass"].color_scheme == "ObsidianaGlass"
        assert artifacts.names["solid"].desktop_theme == "ObsidianaSolid"
        assert artifacts.names["glass"].konsole_profile == "Obsidiana.profile"
        desired = artifacts.desired("solid", ["color-scheme", "konsole"])
        assert {"color-schemes/ObsidianaGlass.colors", "color-schemes/ObsidianaSolid.colors"} <= set(desired)
        assert not any(path.startswith(("plasma/", "preview/")) for path in desired)
        assert b"ColorScheme=ObsidianaSolid" in desired["konsole/Obsidiana.profile"]

    def test_edited_build_is_refused(self, built: Path, tmp_path: Path) -> None:
        import shutil

        copy = tmp_path / "build"
        shutil.copytree(built, copy)
        (copy / "obsidiana/glass/konsole/ObsidianaGlass.colorscheme").write_text("editado", encoding="utf-8")
        with pytest.raises(InstallError, match="difere do manifesto"):
            load_artifacts(copy, "obsidiana")

    def test_missing_build_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(InstallError, match="make build"):
            load_artifacts(tmp_path, "obsidiana")

    def test_build_from_before_the_themes_is_refused(self, tokens: Tokens, tmp_path: Path) -> None:
        """build/<modo>/, sem a pasta do tema: o instalador pede `make build` em vez de adivinhar o tema."""
        out = tmp_path / "build"
        build.write(build.plan(tokens, SRC_DIR, xcursor=fake_xcursors, raster=fake_raster), out, REPO_ROOT)
        with pytest.raises(InstallError, match=r"build de antes dos temas \(sem build/<tema>/\)"):
            load_artifacts(out, "obsidiana")
        with pytest.raises(InstallError, match="build de antes dos temas"):
            build_themes(out)

    def test_theme_info_must_match_its_folder(self, built: Path, tmp_path: Path) -> None:
        import shutil

        copy = tmp_path / "build"
        shutil.copytree(built, copy)
        info = copy / "brasa/theme.json"
        info.write_text(json.dumps({"slug": "obsidiana", "name": "Brasa", "id": "Brasa"}), encoding="utf-8")
        manifest = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
        manifest["files"]["brasa/theme.json"] = hashlib.sha256(info.read_bytes()).hexdigest()
        (copy / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with pytest.raises(InstallError, match=r"brasa/theme\.json: inválido"):
            load_artifacts(copy, "brasa")
        assert load_artifacts(copy, "obsidiana").theme.name == "Obsidiana", "os outros temas continuam valendo"
