from __future__ import annotations

import copy
import shutil
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from gbg.tokens import Tokens, parse_tokens

REPO_ROOT = Path(__file__).resolve().parents[1]
TOKENS_FILE = REPO_ROOT / "palette" / "tokens.toml"
SRC_DIR = REPO_ROOT / "src"


@pytest.fixture(scope="session")
def _base_data() -> dict[str, Any]:
    with TOKENS_FILE.open("rb") as handle:
        return tomllib.load(handle)


@pytest.fixture
def token_data(_base_data: dict[str, Any]) -> dict[str, Any]:
    """Cópia editável dos tokens reais do projeto."""
    return copy.deepcopy(_base_data)


@pytest.fixture
def tokens(token_data: dict[str, Any]) -> Tokens:
    return parse_tokens(token_data)


@pytest.fixture
def src_copy(tmp_path: Path) -> Path:
    """Cópia de src/ que o teste pode alterar."""
    target = tmp_path / "src"
    shutil.copytree(SRC_DIR, target)
    return target


@pytest.fixture
def fake_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """HOME isolado: nenhum teste toca a pasta pessoal real."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    return home


def write_toml_text(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


Mutator = Callable[[dict[str, Any]], None]
