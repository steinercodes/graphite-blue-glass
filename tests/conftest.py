from __future__ import annotations

import copy
import os
import shutil
import tomllib
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from matiz import cursors, svgraster
from matiz.tokens import Tokens, parse_tokens

REPO_ROOT = Path(__file__).resolve().parents[1]
THEMES_DIR = REPO_ROOT / "themes"
# O primeiro tema, completo; os testes de tokens partem dele.
TOKENS_FILE = THEMES_DIR / "obsidiana" / "tokens.toml"
SRC_DIR = REPO_ROOT / "src"

# Os textos do Matiz seguem o idioma do sistema (ADR 0019), lido a cada mensagem: os testes fixam o
# português, o idioma do código (também nos subprocessos); os de tradução escolhem o idioma.
os.environ["LANGUAGE"] = "pt_BR"
os.environ["LANG"] = "pt_BR.UTF-8"
for _variable in ("LC_ALL", "LC_MESSAGES"):
    os.environ.pop(_variable, None)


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
    shutil.copytree(REPO_ROOT / "vendor", tmp_path / "vendor")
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


def fake_xcursors(theme: cursors.CursorTheme, tokens: Tokens, scalable: dict[str, str]) -> dict[str, bytes]:
    """Conversor XCursor de mentira: só o cabeçalho (com a contagem certa de imagens) e o nome.

    O conversor real chama o kcursorgen e o xcursorgen, que demoram e nem sempre estão instalados;
    tests/test_cursors.py o exercita à parte.
    """
    base = theme.output.format(id=tokens.id)
    by_name = {cursor.name: cursor for cursor in theme.cursors}
    files = {}
    for name in [*by_name, *theme.aliases]:
        cursor = by_name[theme.aliases.get(name, name)]
        images = len(cursors.XCURSOR_SIZES) * (int(theme.numbers["frames"]) if cursor.spinner else 1)
        header = b"Xcur" + b"".join(n.to_bytes(4, "little") for n in (16, 0x10000, images))
        files[f"{base}/cursors/{name}"] = header + cursor.name.encode()
    return files


def solid_png(width: int, height: int, rgb: tuple[int, int, int] = (17, 16, 31)) -> bytes:
    """PNG de uma cor só, montado à mão (zlib): pequeno e rápido em qualquer tamanho."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return len(data).to_bytes(4, "big") + body + zlib.crc32(body).to_bytes(4, "big")

    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0])
    rows = (b"\x00" + bytes(rgb) * width) * height
    return (
        svgraster.PNG_SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    )


def fake_raster(svg: str, sizes: list[tuple[int, int]], where: str) -> dict[tuple[int, int], bytes]:
    """Desenhista falso para os testes: um PNG liso por tamanho; tests/test_raster.py testa o real."""
    return {size: solid_png(*size) for size in sizes}


@pytest.fixture(autouse=True)
def _no_real_xcursor(monkeypatch: pytest.MonkeyPatch) -> None:
    """`matiz build` e o editor convertem cursores e desenham PNG com ferramentas externas; nos testes, falsos."""
    monkeypatch.setattr(cursors, "render_xcursors", fake_xcursors)
    monkeypatch.setattr(svgraster, "render_pngs", fake_raster)


def write_toml_text(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


Mutator = Callable[[dict[str, Any]], None]


# --- Instalador ---------------------------------------------------------------


@pytest.fixture(scope="session")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """build/ gerado de todos os temas e dos templates reais, numa pasta temporária."""
    from matiz import build, themes

    out = tmp_path_factory.mktemp("repo") / "build"
    plan = build.plan_themes(themes.load_themes(THEMES_DIR), SRC_DIR, xcursor=fake_xcursors, raster=fake_raster)
    build.write(plan, out, REPO_ROOT)
    return out


# O que o Plasma traz de fábrica, na pasta de sistema falsa do `user_env` (matiz_install.available).
SYSTEM_FILES = (
    "color-schemes/BreezeDark.colors",
    "color-schemes/BreezeLight.colors",
    "plasma/desktoptheme/default/metadata.json",
    "plasma/desktoptheme/breeze-dark/metadata.json",
    "icons/breeze_cursors/cursors/left_ptr",
    "icons/Breeze_Light/cursors/left_ptr",
    "Kvantum/KvArcDark/KvArcDark.kvconfig",
    "icons/breeze/index.theme",
    "icons/breeze-dark/index.theme",
    "plasma/wallpapers/org.kde.image/metadata.json",
    "plasma/wallpapers/org.kde.color/metadata.json",
    "plasma/wallpapers/org.kde.potd/metadata.json",
    "wallpapers/Next/metadata.json",
    "plasma/look-and-feel/org.kde.breeze.desktop/contents/splash/Splash.qml",
)
ORIGINAL_KDEGLOBALS = "[General]\nColorScheme=BreezeDark\n\n[Colors:Window]\nBackgroundNormal=1,2,3\n"
USER_SCHEME = "[General]\nName=Meu esquema\n"


@pytest.fixture
def user_env(tmp_path: Path) -> dict[str, str]:
    """HOME temporário com uma configuração realista: BreezeDark, tema padrão, um esquema do usuário."""
    home = tmp_path / "home"
    (home / ".config").mkdir(parents=True)
    (home / ".config" / "kdeglobals").write_text(ORIGINAL_KDEGLOBALS, encoding="utf-8")
    (home / ".config" / "kwinrc").write_text("[Plugins]\nblurEnabled=true\n", encoding="utf-8")
    schemes = home / ".local" / "share" / "color-schemes"
    schemes.mkdir(parents=True)
    (schemes / "Meu.colors").write_text(USER_SCHEME, encoding="utf-8")
    system = tmp_path / "sistema"
    for name in SYSTEM_FILES:
        (system / name).parent.mkdir(parents=True, exist_ok=True)
        (system / name).write_text("", encoding="utf-8")
    return {
        "HOME": str(home),
        "XDG_CURRENT_DESKTOP": "KDE",
        "XDG_SESSION_TYPE": "wayland",
        # As pastas do sistema também são do teste: o que "existe na máquina" não depende de onde roda.
        "XDG_DATA_DIRS": str(system),
    }


def next_wallpaper(env: dict[str, str]) -> str:
    """O papel de parede padrão do Plasma na pasta de sistema do teste (como /usr/share/wallpapers/Next/)."""
    return (Path(env["XDG_DATA_DIRS"]) / "wallpapers" / "Next").as_uri() + "/"


def snapshot(root: Path) -> dict[str, bytes | None]:
    """Conteúdo de uma árvore inteira (pastas como None), para provar que nada mudou."""
    return {
        str(path.relative_to(root)): (path.read_bytes() if path.is_file() else None) for path in sorted(root.rglob("*"))
    }
