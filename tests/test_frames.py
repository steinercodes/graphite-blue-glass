"""Tema do Plasma: molduras FrameSvg, variantes e metadados."""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from matiz import build, frames
from matiz.errors import ValidationError
from matiz.tokens import Tokens, parse_tokens
from tests.conftest import SRC_DIR

FRAME_FILES = (
    "widgets/panel-background.svg",
    "dialogs/background.svg",
    "widgets/background.svg",
    "widgets/tooltip.svg",
)
SURFACE = {
    "widgets/panel-background.svg": "panel",
    "dialogs/background.svg": "popup",
    "widgets/background.svg": "popup",
    "widgets/tooltip.svg": "tooltip",
}


@pytest.fixture
def plan(tokens: Tokens) -> build.Plan:
    return build.plan(tokens, SRC_DIR)


def _theme(mode: str) -> str:
    return f"{mode}/plasma/desktoptheme/GraphiteBlue{mode.capitalize()}"


def _opacities(svg: bytes) -> set[float]:
    return {float(v) for v in re.findall(rb'fill-opacity="([0-9.]+)"', svg)}


@pytest.mark.parametrize("mode", ["glass", "solid"])
def test_every_variant_exists_in_both_modes(plan: build.Plan, mode: str) -> None:
    # Sem todas as variantes, o Plasma recorreria ao Breeze e misturaria identidades.
    for file in FRAME_FILES:
        for prefix in frames.VARIANTS.values():
            assert f"{_theme(mode)}/{prefix}{file}" in plan.files


@pytest.mark.parametrize("mode", ["glass", "solid"])
@pytest.mark.parametrize("variant", list(frames.VARIANTS))
def test_frames_have_required_elements(plan: build.Plan, mode: str, variant: str) -> None:
    for file in FRAME_FILES:
        data = plan.files[f"{_theme(mode)}/{frames.VARIANTS[variant]}{file}"]
        ids = {element.get("id") for element in ET.fromstring(data).iter()}
        assert frames.required_ids(variant) <= ids, file
        assert ("mask-center" in ids) is (variant == "translucent")


def test_only_glass_translucent_variant_is_translucent(plan: build.Plan, tokens: Tokens) -> None:
    for file in FRAME_FILES:
        expected = tokens.modes["glass"].opacity[SURFACE[file]]
        assert expected < 1.0
        assert _opacities(plan.files[f"{_theme('glass')}/translucent/{file}"]) == {expected}
        for prefix in ("", "opaque/", "solid/"):
            assert _opacities(plan.files[f"{_theme('glass')}/{prefix}{file}"]) == {1.0}
        for prefix in frames.VARIANTS.values():
            assert _opacities(plan.files[f"{_theme('solid')}/{prefix}{file}"]) == {1.0}


def test_frame_opacity_follows_glass_level(tokens: Tokens) -> None:
    low = build.plan(tokens.with_glass_level(0.0), SRC_DIR)
    high = build.plan(tokens.with_glass_level(1.0), SRC_DIR)
    path = f"{_theme('glass')}/translucent/widgets/panel-background.svg"
    assert _opacities(low.files[path]) == {tokens.modes["glass"].opacity_discreet["panel"]}  # type: ignore[index]
    assert _opacities(high.files[path]) == {tokens.modes["glass"].opacity_strong["panel"]}  # type: ignore[index]


def test_metadata_id_matches_theme_directory(plan: build.Plan) -> None:
    for mode in ("glass", "solid"):
        data = json.loads(plan.files[f"{_theme(mode)}/metadata.json"])
        assert data["KPlugin"]["Id"] == f"GraphiteBlue{mode.capitalize()}"
        assert data["X-Plasma-API"] == "5.0"


def test_theme_colors_match_color_scheme(plan: build.Plan) -> None:
    assert plan.files[f"{_theme('glass')}/colors"] == plan.files["glass/color-schemes/GraphiteBlueGlass.colors"]


@pytest.mark.parametrize("radius", [0, 1, 20])
def test_any_radius_produces_valid_frame(token_data: dict[str, Any], radius: int) -> None:
    token_data["geometry"]["radius_large"] = radius
    token_data["geometry"]["border_width"] = min(radius, 1)
    plan = build.plan(parse_tokens(token_data), SRC_DIR)
    assert f"{_theme('glass')}/translucent/dialogs/background.svg" in plan.files


def test_radius_smaller_than_border_is_rejected(token_data: dict[str, Any]) -> None:
    token_data["geometry"]["radius_medium"] = 1
    token_data["geometry"]["border_width"] = 2
    with pytest.raises(ValidationError, match="raio não pode ser menor"):
        build.plan(parse_tokens(token_data), SRC_DIR)


VALID_FRAME = {
    "file": "widgets/x.svg",
    "surface": "panel",
    "fill": "color.surface.window",
    "border": "color.border.strong",
    "radius": "geometry.radius_large",
}


def _frame_toml(**changes: str | None) -> str:
    fields = {**VALID_FRAME, **changes}
    return "[[frame]]\n" + "".join(f'{key} = "{value}"\n' for key, value in fields.items() if value is not None)


@pytest.mark.parametrize(
    ("frame", "message"),
    [
        (_frame_toml(surface="nope"), "surface"),
        (_frame_toml(fill="color.nope"), "token de cor"),
        (_frame_toml(file="../x.svg"), "arquivo inesperado"),
        (_frame_toml(radius="geometry.nope"), "radius"),
        (_frame_toml(fill=None), "precisa exatamente"),
    ],
)
def test_invalid_frame_specs_are_rejected(tokens: Tokens, src_copy: Path, frame: str, message: str) -> None:
    (src_copy / "plasma" / "frames.toml").write_text(frame, encoding="utf-8")
    with pytest.raises(ValidationError, match=message):
        build.plan(tokens, src_copy)


def test_validate_frame_reports_missing_elements() -> None:
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><g id="center"/></svg>'
    issues = build.validate_frame(svg, "t", "translucent")
    assert issues and "mask-center" in issues[0].message


def test_unknown_table_in_components_is_rejected(tokens: Tokens, src_copy: Path) -> None:
    path = src_copy / "components.toml"
    path.write_text(path.read_text(encoding="utf-8") + "\n[[framesett]]\nid = 'x'\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="tabelas desconhecidas"):
        build.plan(tokens, src_copy)
