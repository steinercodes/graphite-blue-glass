from pathlib import Path, PurePosixPath

import pytest

from matiz.errors import UnsafePathError
from matiz.fsutil import atomic_write, check_output_dir, join_inside, safe_relative
from tests.conftest import REPO_ROOT


@pytest.mark.parametrize("name", ["palette", "src", "generator", "docs", "tests", ".git"])
def test_refuses_repository_source_dirs(name: str, fake_home: Path) -> None:
    with pytest.raises(UnsafePathError):
        check_output_dir(REPO_ROOT / name / "out", REPO_ROOT)


def test_refuses_repository_root_and_ancestors(fake_home: Path) -> None:
    for target in (REPO_ROOT, REPO_ROOT.parent):
        with pytest.raises(UnsafePathError):
            check_output_dir(target, REPO_ROOT)


def test_accepts_build_dir_and_temp_dirs(tmp_path: Path, fake_home: Path) -> None:
    assert check_output_dir(REPO_ROOT / "build", REPO_ROOT) == (REPO_ROOT / "build").resolve()
    assert check_output_dir(tmp_path / "out", REPO_ROOT) == (tmp_path / "out").resolve()


@pytest.mark.parametrize("relative", ["", ".config/x", ".local/share/plasma", ".local/share/color-schemes"])
def test_refuses_home_and_user_config(relative: str, fake_home: Path) -> None:
    with pytest.raises(UnsafePathError):
        check_output_dir(fake_home / relative, REPO_ROOT)


def test_refuses_xdg_overrides(tmp_path: Path, fake_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom = tmp_path / "xdgconf"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(custom))
    with pytest.raises(UnsafePathError):
        check_output_dir(custom / "x", REPO_ROOT)


@pytest.mark.parametrize("target", ["/usr/share/color-schemes", "/etc/x", "/"])
def test_refuses_system_dirs(target: str, fake_home: Path) -> None:
    with pytest.raises(UnsafePathError):
        check_output_dir(Path(target), REPO_ROOT)


def test_refuses_symlink_into_protected_dir(tmp_path: Path, fake_home: Path) -> None:
    config = fake_home / ".config"
    config.mkdir()
    link = tmp_path / "innocent"
    link.symlink_to(config)
    with pytest.raises(UnsafePathError):
        check_output_dir(link, REPO_ROOT)


@pytest.mark.parametrize("path", ["", "/abs", "../x", "a/../b", "a//b", "./a"])
def test_safe_relative_rejects(path: str) -> None:
    with pytest.raises(UnsafePathError):
        safe_relative(path)


def test_join_inside_blocks_symlink_escape(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    (base / "link").symlink_to(tmp_path)
    with pytest.raises(UnsafePathError):
        join_inside(base, PurePosixPath("link/x"))


def test_atomic_write_replaces_content(tmp_path: Path) -> None:
    target = tmp_path / "dir" / "file.txt"
    atomic_write(target, b"one")
    atomic_write(target, b"two")
    assert target.read_bytes() == b"two"
    assert [p.name for p in target.parent.iterdir()] == ["file.txt"]
