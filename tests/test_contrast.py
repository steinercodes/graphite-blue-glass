from typing import Any

import pytest

from gbg.color import BLACK, WHITE, Color, contrast_ratio
from gbg.tokens import Tokens, parse_tokens
from gbg.validators.contrast import check, effective_backgrounds, evaluate, max_safe_glass_level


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
    token_data["modes"]["glass"]["opacity_strong"]["sidebar"] = 0.5
    issues = check(parse_tokens(token_data))
    assert any("[glass]" in issue.where and "barra lateral" in issue.where for issue in issues)
    assert not any("[solid]" in issue.where for issue in issues)


def test_low_contrast_color_fails(token_data: dict[str, Any]) -> None:
    token_data["color"]["text"]["on_selection"] = "{palette.mineral_blue}"
    issues = check(parse_tokens(token_data))
    assert any("texto selecionado" in issue.where for issue in issues)


def test_whole_project_level_range_is_legible(tokens: Tokens) -> None:
    assert max_safe_glass_level(tokens) == tokens.modes["glass"].level_max


def test_max_safe_level_stops_before_first_failure(token_data: dict[str, Any]) -> None:
    token_data["modes"]["glass"]["opacity_strong"]["sidebar"] = 0.4
    tokens = parse_tokens(token_data)
    safe = max_safe_glass_level(tokens)
    assert safe is not None
    assert 0.0 < safe < 1.0
    assert check(tokens.with_glass_level(safe)) == []
    assert check(tokens.with_glass_level(round(safe + 0.01, 2))) != []


def test_max_safe_level_is_none_when_minimum_fails(token_data: dict[str, Any]) -> None:
    token_data["modes"]["glass"]["opacity"]["sidebar"] = 0.4
    token_data["modes"]["glass"]["opacity_strong"]["sidebar"] = 0.4
    assert max_safe_glass_level(parse_tokens(token_data)) is None
