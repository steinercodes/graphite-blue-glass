from typing import Any

import pytest

from gbg.color import BLACK, WHITE, Color, contrast_ratio
from gbg.tokens import Tokens, parse_tokens
from gbg.validators.contrast import check, effective_backgrounds, evaluate


def test_project_tokens_pass_in_both_modes(tokens: Tokens) -> None:
    assert check(tokens) == []


def test_opaque_surface_has_single_background() -> None:
    bg = Color(20, 20, 20)
    assert effective_backgrounds(bg, 1.0) == (bg,)


def test_translucent_surface_is_checked_over_black_and_white() -> None:
    bg = Color(0, 0, 0)
    assert effective_backgrounds(bg, 0.8) == (bg.over(BLACK, 0.8), bg.over(WHITE, 0.8))


def test_glass_uses_worst_backdrop(tokens: Tokens) -> None:
    results = {r.rule.label: r for r in evaluate(tokens, "glass")}
    sidebar = results["texto principal na barra lateral"]
    opacity = tokens.modes["glass"].opacity["sidebar"]
    surface = tokens.colors["color.surface.window"]
    expected = contrast_ratio(tokens.colors["color.text.primary"], surface.over(WHITE, opacity))
    assert sidebar.ratio == pytest.approx(expected)
    assert sidebar.worst_background == surface.over(WHITE, opacity)


def test_lower_glass_opacity_can_fail_where_solid_passes(token_data: dict[str, Any]) -> None:
    token_data["modes"]["glass"]["opacity"]["sidebar"] = 0.5
    issues = check(parse_tokens(token_data))
    assert any("[glass]" in issue.where and "barra lateral" in issue.where for issue in issues)
    assert not any("[solid]" in issue.where for issue in issues)


def test_low_contrast_color_fails(token_data: dict[str, Any]) -> None:
    token_data["color"]["text"]["on_selection"] = "{palette.mineral_blue}"
    issues = check(parse_tokens(token_data))
    assert any("texto selecionado" in issue.where for issue in issues)
