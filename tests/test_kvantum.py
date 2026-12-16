"""Tema Kvantum gerado: especificação, SVG, `.kvconfig` e a conferência cruzada entre os dois."""

from __future__ import annotations

import configparser
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from matiz import build, kvantum
from matiz.errors import ValidationError
from matiz.render import render
from matiz.tokens import Tokens, parse_tokens
from tests.conftest import SRC_DIR

ENTRY: dict[str, object] = {"id": "kvantum-svg", "spec": "kvantum/theme.toml", "output": "x/{id}{mode}.svg"}
THEME = "themes/GraphiteBlue{mode}/Kvantum/GraphiteBlue{mode}"


def files(token_data: dict[str, Any], src: Path = SRC_DIR) -> dict[str, str]:
    plan = build.plan(parse_tokens(token_data), src)
    return {path: data.decode("utf-8") for path, data in plan.files.items() if "/Kvantum/" in path}


def kvconfig(text: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=True)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(text)
    return parser


def ids(svg: str) -> set[str]:
    return {node.get("id", "") for node in ET.fromstring(svg).iter()} - {""}


def test_every_planned_element_is_in_the_svg(tokens: Tokens) -> None:
    (spec,) = kvantum.load_kvantum(SRC_DIR, [ENTRY], tokens)
    for mode in ("glass", "solid"):
        drawn = ids(kvantum.render_svg(spec, tokens, mode))
        missing = [element for element in kvantum.element_ids(spec) if element not in drawn]
        assert not missing, missing


def test_the_config_cites_only_elements_that_exist(token_data: dict[str, Any]) -> None:
    out = files(token_data)
    for mode in ("Glass", "Solid"):
        base = f"{mode.lower()}/{THEME.format(mode=mode)}"
        assert kvantum.validate_theme(out[f"{base}.kvconfig"], out[f"{base}.svg"], base) == []


def test_cross_check_reports_a_missing_element() -> None:
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect id="button-normal-top"/><rect id="button-normal"/></svg>'
    config = (
        "[PanelButtonCommand]\nframe.element=button\ninterior.element=button\nframe.expansion=12\n"
        "[Menu]\nframe.element=menu\ninterior.element=menu\n"
        "[CheckBox]\nindicator.element=checkbox\n"
        "[GroupBox]\nframe=false\nframe.element=ausente\n"
    )
    found = [issue.message for issue in kvantum.validate_theme(config, svg, "teste")]
    assert found == [
        "[PanelButtonCommand] frame.expansion sem o marcador expand-button-normal",
        "[Menu] frame.element=menu: sem peças no SVG",
        "[Menu] interior.element=menu: sem menu-normal no SVG",
        "[CheckBox] indicator.element=checkbox: nada no SVG",
    ]


def test_build_fails_on_a_key_kvantum_does_not_read(token_data: dict[str, Any], src_copy: Path) -> None:
    """O Kvantum ignora uma chave desconhecida sem aviso: um erro de digitação reprova o build."""
    template = src_copy / "kvantum/theme.kvconfig.in"
    text = template.read_text(encoding="utf-8")
    assert text.count("popup_blurring=") == 1
    template.write_text(text.replace("popup_blurring=", "popup_bluring=", 1), encoding="utf-8")
    with pytest.raises(ValidationError, match=r"chaves que o Kvantum 1\.1\.9 não lê: popup_bluring"):
        files(token_data, src_copy)


def test_build_fails_when_the_template_cites_an_undrawn_element(token_data: dict[str, Any], src_copy: Path) -> None:
    template = src_copy / "kvantum/theme.kvconfig.in"
    text = template.read_text(encoding="utf-8")
    template.write_text(text.replace("frame.element=menu\n", "frame.element=menu-inexistente\n", 1), encoding="utf-8")
    with pytest.raises(ValidationError, match=r"frame\.element=menu-inexistente: sem peças no SVG"):
        files(token_data, src_copy)


def test_expansion_doubles_the_token_radius(token_data: dict[str, Any]) -> None:
    """O Kvantum desenha os cantos com metade de frame.expansion: o dobro do raio dá o raio do token."""
    token_data["geometry"]["radius_medium"] = 9
    out = files(token_data)
    button = kvconfig(out[f"glass/{THEME.format(mode='Glass')}.kvconfig"])["PanelButtonCommand"]
    assert button["frame.expansion"] == "18"


def test_glass_is_translucent_and_solid_is_opaque(token_data: dict[str, Any]) -> None:
    out = files(token_data)
    glass = kvconfig(out[f"glass/{THEME.format(mode='Glass')}.kvconfig"])
    solid = kvconfig(out[f"solid/{THEME.format(mode='Solid')}.kvconfig"])
    # Sem composite=true e um interior de janela, o Kvantum ignora translucent_windows.
    assert glass["%General"]["composite"] == "true" and glass["Window"]["interior"] == "true"
    assert glass["%General"]["translucent_windows"] == glass["%General"]["blurring"] == "true"
    assert solid["%General"]["translucent_windows"] == solid["%General"]["blurring"] == "false"
    # A opacidade segue o nível de Glass; no nível 0 vale a base, modes.glass.opacity.
    token_data["modes"]["glass"]["level"] = 0.0
    out = files(token_data)
    glass = kvconfig(out[f"glass/{THEME.format(mode='Glass')}.kvconfig"])
    opacity = token_data["modes"]["glass"]["opacity"]["window"]
    assert glass["GeneralColors"]["window.color"].endswith(f"{int(opacity * 255 + 0.5):02X}")
    assert re.fullmatch(r"#[0-9A-F]{6}FF", solid["GeneralColors"]["window.color"])


def test_spec_errors_are_reported_together(tokens: Tokens, src_copy: Path) -> None:
    spec = src_copy / "kvantum/theme.toml"
    text = spec.read_text(encoding="utf-8")
    text = text.replace('name = "menu"', 'name = "button"', 1)
    text = text.replace('"color.surface.window"', '"color.nao.existe"', 1)
    spec.write_text(text, encoding="utf-8")
    with pytest.raises(ValidationError) as error:
        kvantum.load_kvantum(src_copy, [ENTRY], tokens)
    message = str(error.value)
    assert "button" in message and "repetid" in message
    assert "color.nao.existe" in message


@pytest.mark.parametrize(("value", "text"), [(0, "00"), (171, "AB"), (255, "FF")])
def test_byte_filter(value: int, text: str) -> None:
    assert render("{{ v | byte }}", {"v": value}, "teste") == text


@pytest.mark.parametrize("value", [-1, 256, 1.5, True])
def test_byte_filter_refuses_other_values(value: object) -> None:
    with pytest.raises((TypeError, ValidationError)):
        render("{{ v | byte }}", {"v": value}, "teste")
