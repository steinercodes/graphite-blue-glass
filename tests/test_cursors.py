"""Tema de cursores: especificação, SVGs e metadata.json do Plasma 6 e a conversão para XCursor."""

from __future__ import annotations

import configparser
import dataclasses
import json
import re
import shutil
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from matiz import build, cursors
from matiz.errors import ValidationError
from matiz.tokens import Tokens, parse_tokens
from tests.conftest import REPO_ROOT, SRC_DIR, fake_xcursors

# A entrada real do components.toml: o teste segue o destino declarado lá.
(ENTRY,) = tomllib.loads((SRC_DIR / "components.toml").read_text(encoding="utf-8"))["cursortheme"]
BASE = "home/.icons/GraphiteBlue-cursors"
BREEZE_NAMES = REPO_ROOT / "tests/data/breeze-6.8.4-cursors.txt"
# Nomes do Breeze que o tema deixa, de propósito, para o Breeze herdado: um cursor de pirata
# (brincadeira do X11) e o cursor de reserva do próprio KWin.
INHERITED = {"pirate", "wayland-cursor"}
# O conversor de verdade: o conftest o troca por um falso em todos os testes (autouse), depois
# da importação deste módulo.
REAL_XCURSORS = cursors.render_xcursors


def load(tokens: Tokens, src: Path = SRC_DIR) -> cursors.CursorTheme:
    (theme,) = cursors.load_cursor_themes(src, [ENTRY], tokens)
    return theme


def breeze_names() -> set[str]:
    lines = BREEZE_NAMES.read_text(encoding="utf-8").splitlines()
    return {line for line in lines if line and not line.startswith("#")}


def test_every_breeze_name_is_drawn_or_left_to_breeze_on_purpose(tokens: Tokens) -> None:
    """Um nome que falta cai no Breeze herdado: o cursor mudaria de estilo no meio do uso."""
    theme = load(tokens)
    ours = {cursor.name for cursor in theme.cursors} | set(theme.aliases)
    assert len(breeze_names()) == 115
    assert breeze_names() - ours == INHERITED
    assert ours <= breeze_names(), "nome inventado não é pedido por nenhum aplicativo"


def test_scalable_theme_has_one_folder_per_name_and_index(tokens: Tokens) -> None:
    theme = load(tokens)
    files = cursors.render_scalable(theme, tokens)
    scalable = f"{BASE}/cursors_scalable/"
    folders = {path.removeprefix(scalable).split("/")[0] for path in files if path.startswith(scalable)}
    assert folders == {cursor.name for cursor in theme.cursors} | set(theme.aliases)
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(files[f"{BASE}/index.theme"])
    assert parser["Icon Theme"]["Inherits"] == "breeze_cursors"
    # Apelido é cópia (o instalador recusa links simbólicos) e igual ao cursor que imita.
    for alias, target in theme.aliases.items():
        assert (
            files[f"{BASE}/cursors_scalable/{alias}/metadata.json"]
            == (files[f"{BASE}/cursors_scalable/{target}/metadata.json"])
        )


def test_metadata_matches_the_svgs_and_animations(tokens: Tokens) -> None:
    theme = load(tokens)
    files = cursors.render_scalable(theme, tokens)
    for cursor in theme.cursors:
        folder = f"{BASE}/cursors_scalable/{cursor.name}"
        frames = json.loads(files[f"{folder}/metadata.json"])
        assert cursors.validate_metadata(files[f"{folder}/metadata.json"], folder) == []
        expected = 18 if cursor.spinner else 1
        assert len(frames) == expected, cursor.name
        for frame in frames:
            assert f"{folder}/{frame['filename']}" in files
            assert frame["nominal_size"] == 24
            assert 0 <= frame["hotspot_x"] <= 32 and 0 <= frame["hotspot_y"] <= 32
            assert ("delay" in frame) == bool(cursor.spinner)
    wait = [files[f"{BASE}/cursors_scalable/wait/wait-{n:02d}.svg"] for n in (1, 2)]
    assert wait[0] != wait[1], "os quadros do giro precisam diferir"


def test_svgs_are_safe_and_carry_token_colors(token_data: dict[str, Any]) -> None:
    tokens = parse_tokens(token_data)
    files = cursors.render_scalable(load(tokens), tokens)
    body = tokens.colors["palette.ink"].hex
    for path, text in files.items():
        if path.endswith(".svg"):
            assert build.validate_svg(text, path) == []
            root = ET.fromstring(text)
            assert (root.get("width"), root.get("height")) == ("32", "32")
    assert body in files[f"{BASE}/cursors_scalable/default/default.svg"]
    token_data["palette"]["ink"] = "#203040"
    changed = parse_tokens(token_data)
    default = cursors.render_scalable(load(changed), changed)[f"{BASE}/cursors_scalable/default/default.svg"]
    assert body not in default and changed.colors["palette.ink"].hex in default


def test_the_arrow_points_at_its_hotspot(tokens: Tokens) -> None:
    """O ponto ativo da seta é a ponta dela: o primeiro ponto do caminho."""
    theme = load(tokens)
    default = next(cursor for cursor in theme.cursors if cursor.name == "default")
    tip = re.match(r"M([\d.]+),([\d.]+)", theme.shapes["arrow"].fill[0])
    assert tip is not None
    assert default.hotspot == (float(tip.group(1)), float(tip.group(2)))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["cursor"][0].update(shapes=["nada"]), "formas inexistentes"),
        (lambda d: d["cursor"][0].update(hotspot=[40, 2]), "hotspot"),
        (lambda d: d["aliases"].update(teste="nada"), "cursor inexistente"),
        (lambda d: d["aliases"].update(default="text"), "igual a um cursor"),
        (lambda d: d["style"].update(body="color.nada"), "token de cor inexistente"),
        (lambda d: d["shape"][0].update(fill=["M0,0 <script>"]), "caminho SVG"),
        (lambda d: d["cursor"].append(dict(d["cursor"][0])), "cursor repetido"),
        (lambda d: d["cursor"][0].update(spinner="badge", badge="copy"), "spinner"),
    ],
)
def test_spec_errors_are_reported(tokens: Tokens, src_copy: Path, change: Any, message: str) -> None:
    import tomllib

    spec = src_copy / "cursors/cursors.toml"
    data = tomllib.loads(spec.read_text(encoding="utf-8"))
    change(data)
    spec.write_text(_dump(data), encoding="utf-8")
    with pytest.raises(ValidationError, match=message):
        load(tokens, src_copy)


def _dump(data: dict[str, Any]) -> str:
    """TOML mínimo para a especificação (tabelas, listas de tabelas e valores simples)."""

    def value(item: object) -> str:
        return json.dumps(item) if not isinstance(item, bool) else str(item).lower()

    lines: list[str] = []
    for key, item in data.items():
        if isinstance(item, dict):
            lines.append(f"[{key}]")
            lines += [f"{json.dumps(k)} = {value(v)}" for k, v in item.items()]
        else:
            for table in item:
                lines.append(f"[[{key}]]")
                lines += [f"{k} = {value(v)}" for k, v in table.items()]
    return "\n".join(lines) + "\n"


def test_build_carries_the_cursor_theme_in_both_modes(tokens: Tokens) -> None:
    result = build.plan(tokens, SRC_DIR)
    for mode in ("glass", "solid"):
        assert f"{mode}/{BASE}/cursors_scalable/default/default.svg" in result.files
        assert not any(path.startswith(f"{mode}/{BASE}/cursors/") for path in result.files), "sem conversor"
    converted = build.plan(tokens, SRC_DIR, xcursor=fake_xcursors)
    assert converted.files[f"glass/{BASE}/cursors/left_ptr"] == converted.files[f"glass/{BASE}/cursors/default"]


def test_build_refuses_incomplete_or_broken_xcursor_output(tokens: Tokens) -> None:
    def missing_alias(theme: cursors.CursorTheme, tok: Tokens, scalable: dict[str, str]) -> dict[str, bytes]:
        files = fake_xcursors(theme, tok, scalable)
        del files[f"{BASE}/cursors/left_ptr"]
        return files

    def one_frame(theme: cursors.CursorTheme, tok: Tokens, scalable: dict[str, str]) -> dict[str, bytes]:
        files = fake_xcursors(theme, tok, scalable)
        files[f"{BASE}/cursors/wait"] = files[f"{BASE}/cursors/default"]
        return files

    with pytest.raises(ValidationError, match="left_ptr: XCursor ausente"):
        build.plan(tokens, SRC_DIR, xcursor=missing_alias)
    with pytest.raises(ValidationError, match=r"wait: 11 imagens; esperado 198"):
        build.plan(tokens, SRC_DIR, xcursor=one_frame)


TOOLS = [shutil.which(cursors.KCURSORGEN), shutil.which(cursors.XCURSORGEN)]


@pytest.mark.skipif(
    None in TOOLS, reason="kcursorgen (pacote breeze) e xcursorgen (pacote xorg-xcursorgen) são precisos"
)
def test_real_conversion_is_complete_and_reproducible(tokens: Tokens) -> None:
    """O conversor de verdade, num tema reduzido (uma seta, um giro e um apelido), duas vezes."""
    theme = load(tokens)
    small = dataclasses.replace(
        theme,
        cursors=tuple(cursor for cursor in theme.cursors if cursor.name in {"default", "wait"}),
        aliases={"left_ptr": "default"},
    )
    scalable = cursors.render_scalable(small, tokens)
    first = REAL_XCURSORS(small, tokens, scalable)
    assert set(first) == {f"{BASE}/cursors/{name}" for name in ("default", "wait", "left_ptr")}
    assert cursors.validate_xcursors(small, tokens, first) == []
    assert first == REAL_XCURSORS(small, tokens, scalable), "a mesma entrada gera os mesmos bytes"


def test_missing_converter_tools_are_named(tokens: Tokens, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "/nenhum")
    theme = load(tokens)
    with pytest.raises(ValidationError, match="xcursorgen \\(pacote xorg-xcursorgen\\)"):
        REAL_XCURSORS(theme, tokens, cursors.render_scalable(theme, tokens))


def test_light_shapes_swap_body_and_outline(tokens: Tokens) -> None:
    """A mão é clara com contorno escuro; a seta, escura com contorno claro."""
    files = cursors.render_scalable(load(tokens), tokens)
    dark, light = tokens.colors["palette.ink"].hex, tokens.colors["palette.white"].hex
    hand = load(tokens).shapes["hand"].fill[0]
    pointer = files[f"{BASE}/cursors_scalable/pointer/pointer.svg"]
    assert f'<path d="{hand}" fill="{dark}" stroke="{dark}"' in pointer, "contorno escuro"
    assert f'<path d="{hand}" fill="{light}"/>' in pointer, "corpo claro"
    arrow = load(tokens).shapes["arrow"].fill[0]
    default = files[f"{BASE}/cursors_scalable/default/default.svg"]
    assert f'<path d="{arrow}" fill="{light}" stroke="{light}"' in default
    assert f'<path d="{arrow}" fill="{dark}"/>' in default
