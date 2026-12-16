import io
from pathlib import Path

import pytest

from matiz.cli import main


def _run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(list(argv), out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def test_validate_succeeds_on_project_tokens() -> None:
    code, out, err = _run("validate")
    assert code == 0, err
    assert out.startswith("OK: Brasa (brasa):"), "todos os temas, em ordem"
    assert "OK: Obsidiana (obsidiana):" in out
    assert "Nível Glass: 0.4" in out


def test_validate_reports_errors_with_exit_1(tmp_path: Path) -> None:
    overlay = tmp_path / "o.toml"
    overlay.write_text('[palette]\nobsidian = "azul"\n', encoding="utf-8")
    code, _, err = _run("validate", "--theme", "obsidiana", "--overrides", str(overlay))
    assert code == 1
    assert "palette.obsidian" in err


def test_overrides_need_a_single_theme(tmp_path: Path) -> None:
    overlay = tmp_path / "o.toml"
    overlay.write_text('[palette]\nobsidian = "#101010"\n', encoding="utf-8")
    code, _, err = _run("validate", "--overrides", str(overlay))
    assert code == 1 and "um tema só" in err
    assert _run("validate", "--theme", "brasa", "--overrides", str(overlay))[0] == 0


def test_build_and_check_roundtrip(tmp_path: Path, fake_home: Path) -> None:
    out = tmp_path / "out"
    assert _run("build", "--check", "--out", str(out))[0] == 1
    assert _run("build", "--out", str(out))[0] == 0
    code, stdout, _ = _run("build", "--check", "--out", str(out))
    assert code == 0, stdout
    assert not list(tmp_path.glob("out/**/*.tmp"))


def test_build_refuses_unsafe_destination(fake_home: Path) -> None:
    code, _, err = _run("build", "--out", str(fake_home / ".local/share/color-schemes"))
    assert code == 1
    assert "não instala nada" in err
    assert not (fake_home / ".local").exists()


def test_contrast_report_lists_both_modes() -> None:
    code, out, _ = _run("contrast", "--theme", "obsidiana")
    assert code == 0
    assert "== Glass ==" in out
    assert "== Solid ==" in out


def test_usage_error_exits_2() -> None:
    with pytest.raises(SystemExit) as exc:
        _run("nope")
    assert exc.value.code == 2


def test_contrast_at_other_glass_level() -> None:
    code, out, _ = _run("contrast", "--theme", "obsidiana", "--mode", "glass", "--glass-level", "1")
    assert code == 0
    assert out.startswith("# Obsidiana (obsidiana)\nNível Glass: 1 ")


def test_contrast_rejects_level_outside_range() -> None:
    code, _, err = _run("contrast", "--glass-level", "2")
    assert code == 1
    assert "fora da faixa" in err
