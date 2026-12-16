"""SVG -> PNG no build (`[[raster]]`, matiz.svgraster): validação das entradas e o desenhista real."""

from __future__ import annotations

import importlib.util
import struct
import time
import zlib
from pathlib import Path

import pytest

from matiz import build, svgraster
from matiz.errors import ValidationError
from matiz.tokens import Tokens
from tests.conftest import fake_raster

# Capturado antes da fixture automática que troca o desenhista pelo falso (conftest).
REAL_RENDER = svgraster.render_pngs
HAS_PYSIDE = importlib.util.find_spec("PySide6") is not None
needs_pyside = pytest.mark.skipif(not HAS_PYSIDE, reason="PySide6 não encontrado")

SMALL_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20" viewBox="0 0 40 20">
<rect width="40" height="20" fill="#11101F"/><rect x="20" width="20" height="20" fill="#A47CF3"/></svg>"""


def _add_raster(src: Path, entry: str) -> None:
    with (src / "components.toml").open("a", encoding="utf-8") as handle:
        handle.write("\n[[raster]]\n" + entry + "\n")


def _pixels(data: bytes) -> list[bytes]:
    """Linhas RGB de um PNG de 8 bits sem entrelaçamento, desfazendo os filtros de linha (PNG 1.2, 6)."""
    position, idat, width = 8, b"", 0
    while position < len(data):
        length = struct.unpack(">I", data[position : position + 4])[0]
        kind = data[position + 4 : position + 8]
        body = data[position + 8 : position + 8 + length]
        if kind == b"IHDR":
            width = struct.unpack(">I", body[:4])[0]
            assert body[8:10] == bytes([8, 2]) and body[12] == 0, "RGB de 8 bits, sem entrelaçamento"
        elif kind == b"IDAT":
            idat += body
        position += 12 + length
    raw, stride, bpp = zlib.decompress(idat), width * 3, 3
    rows: list[bytes] = []
    previous = bytes(stride)
    for start in range(0, len(raw), stride + 1):
        kind, line = raw[start], bytearray(raw[start + 1 : start + 1 + stride])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = previous[x]
            c = previous[x - bpp] if x >= bpp else 0
            if kind == 1:
                line[x] = (line[x] + a) & 0xFF
            elif kind == 2:
                line[x] = (line[x] + b) & 0xFF
            elif kind == 3:
                line[x] = (line[x] + (a + b) // 2) & 0xFF
            elif kind == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
        previous = bytes(line)
        rows.append(previous)
    return rows


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ('id = "x"\ntemplate = "wallpaper/wallpaper.svg.in"\noutput = "x/{size}.png"', "precisa exatamente"),
        ('id = "x"\ntemplate = "wallpaper/wallpaper.svg.in"\noutput = "x/{size}.png"\nsizes = ["2560*1080"]', "sizes"),
        ('id = "x"\ntemplate = "wallpaper/wallpaper.svg.in"\noutput = "x/fixo.png"\nsizes = ["2560x1080"]', "{size}"),
        ('id = "x"\ntemplate = "wallpaper/wallpaper.svg.in"\noutput = "x/{size}.jpg"\nsizes = ["2560x1080"]', ".png"),
        ('id = "x"\ntemplate = "nada.svg.in"\noutput = "x/{size}.png"\nsizes = ["2560x1080"]', "inexistente"),
        ('id = "x"\ntemplate = "../fora.svg"\noutput = "x/{size}.png"\nsizes = ["2560x1080"]', ".."),
        # Proporção diferente da do desenho: o PNG sairia esticado.
        (
            'id = "x"\ntemplate = "wallpaper/wallpaper.svg.in"\noutput = "x/{size}.png"\nsizes = ["1920x1080"]',
            "proporção",
        ),
    ],
)
def test_raster_entries_are_validated(tokens: Tokens, src_copy: Path, entry: str, message: str) -> None:
    _add_raster(src_copy, entry)
    with pytest.raises(ValidationError, match=message.replace("{", r"\{").replace("}", r"\}").replace(".", r"\.")):
        build.plan(tokens, src_copy, raster=fake_raster)


def test_bad_renderer_output_is_refused(tokens: Tokens, src_copy: Path) -> None:
    def wrong_size(svg: str, sizes: list[tuple[int, int]], where: str) -> dict[tuple[int, int], bytes]:
        return {size: fake_raster(svg, [(10, 10)], where)[(10, 10)] for size in sizes}

    with pytest.raises(ValidationError, match="não gerou um PNG de 2560x1080"):
        build.plan(tokens, src_copy, raster=wrong_size)


def test_without_renderer_there_are_no_images(tokens: Tokens, src_copy: Path) -> None:
    """`matiz validate` não desenha (como os XCursor): as imagens só saem no `matiz build`."""
    files = build.plan(tokens, src_copy).files
    assert not [path for path in files if path.endswith(".png")]


def test_png_size_reads_the_header() -> None:
    assert svgraster.png_size(fake_raster("", [(7, 3)], "")[(7, 3)]) == (7, 3)
    assert svgraster.png_size(b"GIF89a") is None


@needs_pyside
def test_real_renderer_draws_each_size(tmp_path: Path) -> None:
    images = REAL_RENDER(SMALL_SVG, [(40, 20), (80, 40)], "teste")
    assert {size: svgraster.png_size(data) for size, data in images.items()} == {(40, 20): (40, 20), (80, 40): (80, 40)}
    row = _pixels(images[(40, 20)])[10]
    assert row[:3] == bytes.fromhex("11101F") and row[-3:] == bytes.fromhex("A47CF3"), "as cores do desenho"


@needs_pyside
def test_real_renderer_refuses_svg_warnings() -> None:
    """Um filtro que o QtSvg ignora (região grande demais) reprova o build, em vez de sumir do desenho."""
    huge = SMALL_SVG.replace(
        "<rect x=",
        '<filter id="f" x="-2000%" y="-2000%" width="4000%" height="4000%"><feGaussianBlur stdDeviation="3"/></filter>'
        '<rect filter="url(#f)" x=',
    )
    with pytest.raises(ValidationError, match="o QtSvg avisou"):
        REAL_RENDER(huge, [(4000, 2000)], "teste")


@needs_pyside
def test_real_wallpaper_is_reproducible(built: Path) -> None:
    """Regra 6 do projeto: o mesmo SVG gera os mesmos bytes (sem data nem metadados variáveis)."""
    svg = (built / "obsidiana/glass/preview/wallpaper.svg").read_text(encoding="utf-8")
    first = REAL_RENDER(svg, [(2560, 1080)], "papel de parede")
    second = REAL_RENDER(svg, [(2560, 1080)], "papel de parede")
    assert first == second
    # Uma coluna do meio de cima a baixo: céu, serra e lago têm cores diferentes.
    column = {row[1280 * 3 : 1280 * 3 + 3] for row in _pixels(first[(2560, 1080)])}
    assert len(column) > 100, "um desenho, não uma cor lisa"


@needs_pyside
def test_user_logging_rules_cannot_hide_svg_warnings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Um QT_LOGGING_RULES ou qtlogging.ini do usuário desligando qt.svg não esconde o filtro perdido."""
    monkeypatch.setenv("QT_LOGGING_RULES", "*=false")
    ini = tmp_path / "config/QtProject/qtlogging.ini"
    ini.parent.mkdir(parents=True)
    ini.write_text("[Rules]\n*=false\n", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    huge = SMALL_SVG.replace(
        "<rect x=",
        '<filter id="f" x="-2000%" y="-2000%" width="4000%" height="4000%"><feGaussianBlur stdDeviation="3"/></filter>'
        '<rect filter="url(#f)" x=',
    )
    with pytest.raises(ValidationError, match="o QtSvg avisou"):
        REAL_RENDER(huge, [(4000, 2000)], "teste")


def _fake_python(tmp_path: Path, body: str) -> str:
    script = tmp_path / "python-falso"
    script.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    script.chmod(0o755)
    return str(script)


def test_missing_pyside_is_reported(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = _fake_python(tmp_path, 'echo "falta o PySide6 (pacote pyside6)" >&2; exit 2')
    monkeypatch.setattr(svgraster.sys, "executable", fake)
    with pytest.raises(ValidationError, match="falhou \\(2\\): falta o PySide6"):
        REAL_RENDER(SMALL_SVG, [(40, 20)], "teste")


def test_slow_drawings_are_stopped_at_the_deadline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Um prazo só para todos os tamanhos; quem passar dele é encerrado, sem processo sobrando."""
    marker = tmp_path / "pids"
    fake = _fake_python(tmp_path, f'echo $$ >> "{marker}"; exec sleep 30')
    monkeypatch.setattr(svgraster.sys, "executable", fake)
    monkeypatch.setattr(svgraster, "TIMEOUT", 1)
    started = time.monotonic()
    with pytest.raises(ValidationError, match="passou de 1 s"):
        REAL_RENDER(SMALL_SVG, [(40, 20), (80, 40)], "teste")
    assert time.monotonic() - started < 10, "o prazo vale para todos juntos, não um por tamanho"
    for pid in marker.read_text(encoding="utf-8").split():
        assert not Path(f"/proc/{pid}").exists(), f"processo {pid} sobrou"
