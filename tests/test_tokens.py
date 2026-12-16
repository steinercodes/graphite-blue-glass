from pathlib import Path
from typing import Any

import pytest

from matiz.color import Color
from matiz.errors import ValidationError
from matiz.tokens import load_tokens, merge_overrides, parse_tokens
from tests.conftest import TOKENS_FILE


def _messages(exc: pytest.ExceptionInfo[ValidationError]) -> list[str]:
    return [str(issue) for issue in exc.value.issues]


def test_project_tokens_are_valid() -> None:
    tokens = load_tokens(TOKENS_FILE)
    assert tokens.id == "GraphiteBlue"
    assert set(tokens.modes) == {"glass", "solid"}
    assert tokens.modes["solid"].is_opaque
    assert not tokens.modes["glass"].is_opaque
    assert tokens.colors["color.surface.view"] == Color.from_hex("#141621")


def test_references_and_mix_are_resolved(token_data: dict[str, Any]) -> None:
    token_data["palette"]["graphite"] = "#000000"
    token_data["palette"]["night"] = "#646464"
    tokens = parse_tokens(token_data)
    # view_alt -> mix(night, graphite, 0.6); window -> {palette.graphite}
    assert tokens.colors["color.surface.view_alt"] == Color(40, 40, 40)
    assert tokens.colors["color.surface.window"] == Color(0, 0, 0)


def test_all_problems_are_reported_together(token_data: dict[str, Any]) -> None:
    token_data["palette"]["obsidian"] = "#12345"
    token_data["geometry"]["radius_small"] = -1
    del token_data["typography"]["ui_family"]
    token_data["color"]["text"]["typo"] = "#FFFFFF"
    with pytest.raises(ValidationError) as exc:
        parse_tokens(token_data)
    text = "\n".join(_messages(exc))
    assert "palette.obsidian" in text
    assert "geometry.radius_small" in text
    assert "typography.ui_family: obrigatório e ausente" in text
    assert "color.text.typo: chave desconhecida" in text


def test_unknown_reference_is_reported(token_data: dict[str, Any]) -> None:
    token_data["color"]["text"]["primary"] = "{palette.does_not_exist}"
    with pytest.raises(ValidationError, match="inexistente"):
        parse_tokens(token_data)


def test_reference_cycle_is_reported(token_data: dict[str, Any]) -> None:
    token_data["palette"]["obsidian"] = "{palette.graphite}"
    token_data["palette"]["graphite"] = "mix({palette.obsidian}, #000000, 0.5)"
    with pytest.raises(ValidationError, match="referência circular"):
        parse_tokens(token_data)


def test_solid_mode_must_be_opaque(token_data: dict[str, Any]) -> None:
    token_data["modes"]["solid"]["opacity"]["view"] = 0.9
    token_data["modes"]["solid"]["blur"] = True
    with pytest.raises(ValidationError) as exc:
        parse_tokens(token_data)
    text = "\n".join(_messages(exc))
    assert "modes.solid.opacity.view" in text
    assert "modes.solid.blur" in text


def test_modes_must_share_the_same_keys(token_data: dict[str, Any]) -> None:
    del token_data["modes"]["glass"]["opacity"]["panel"]
    with pytest.raises(ValidationError, match=r"modes\.glass\.opacity\.panel: obrigatório"):
        parse_tokens(token_data)


def test_contrast_rule_must_name_existing_colors(token_data: dict[str, Any]) -> None:
    token_data["contrast"].append({"fg": "color.text.nope", "bg": "color.surface.view", "min": 4.5})
    with pytest.raises(ValidationError, match="token de cor inexistente"):
        parse_tokens(token_data)


def test_unsupported_schema_version(token_data: dict[str, Any]) -> None:
    token_data["meta"]["schema"] = 2
    with pytest.raises(ValidationError, match="versão de esquema"):
        parse_tokens(token_data)


def test_invalid_toml_reports_file(tmp_path: Path) -> None:
    broken = tmp_path / "tokens.toml"
    broken.write_text("[meta\nname=", encoding="utf-8")
    with pytest.raises(ValidationError, match="TOML inválido"):
        load_tokens(broken)


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="arquivo não encontrado"):
        load_tokens(tmp_path / "missing.toml")


class TestOverrides:
    def test_override_replaces_leaf(self, token_data: dict[str, Any]) -> None:
        merged = merge_overrides(token_data, {"palette": {"violet": "#A98BF0"}})
        assert merged["palette"]["violet"] == "#A98BF0"
        assert token_data["palette"]["violet"] == "#BD93F9", "a base não pode ser alterada"

    def test_override_may_add_palette_color(self, token_data: dict[str, Any]) -> None:
        merged = merge_overrides(
            token_data,
            {"palette": {"my_blue": "#7088B0"}, "color": {"accent": {"base": "{palette.my_blue}"}}},
        )
        assert parse_tokens(merged).colors["color.accent.base"] == Color.from_hex("#7088B0")

    @pytest.mark.parametrize(
        "overlay",
        [
            {"color": {"text": {"new_role": "#FFFFFF"}}},
            {"geometry": 3},
            {"palette": {"obsidian": {"nested": "#000000"}}},
            {"contrast": []},
            {"meta": {"name": "Outro"}},
            {"unknown_section": {}},
        ],
    )
    def test_invalid_override_is_rejected_entirely(self, token_data: dict[str, Any], overlay: dict[str, Any]) -> None:
        with pytest.raises(ValidationError):
            merge_overrides(token_data, overlay)

    def test_override_that_breaks_contrast_is_caught_downstream(self, tmp_path: Path) -> None:
        overlay = tmp_path / "overrides.toml"
        overlay.write_text('[color.text]\nprimary = "#30343C"\n', encoding="utf-8")
        tokens = load_tokens(TOKENS_FILE, overlay)
        from matiz.validators import contrast

        assert any("texto principal" in str(issue) for issue in contrast.check(tokens))


class TestGlassLevel:
    def test_opacity_interpolates_with_level(self, token_data: dict[str, Any]) -> None:
        glass = token_data["modes"]["glass"]
        glass["opacity"]["header"], glass["opacity_strong"]["header"] = 1.0, 0.5
        for level, expected in ((0.0, 1.0), (0.5, 0.75), (1.0, 0.5)):
            glass["level"] = level
            assert parse_tokens(token_data).modes["glass"].opacity["header"] == expected

    def test_at_level_respects_range(self, tokens: Any) -> None:
        assert tokens.with_glass_level(1.0).modes["glass"].level == 1.0
        with pytest.raises(ValueError, match="fora da faixa"):
            tokens.with_glass_level(1.5)
        with pytest.raises(ValueError, match="não tem nível"):
            tokens.modes["solid"].at_level(0.5)

    @pytest.mark.parametrize(
        ("changes", "where"),
        [
            ({"level": 0.9, "level_max": 0.8}, "modes.glass.level"),
            ({"level_min": 0.5, "level_max": 0.5, "level": 0.5}, "modes.glass.level_min"),
            ({"level": 1.2}, "modes.glass.level"),
        ],
    )
    def test_invalid_level_configuration(
        self, token_data: dict[str, Any], changes: dict[str, float], where: str
    ) -> None:
        token_data["modes"]["glass"].update(changes)
        with pytest.raises(ValidationError) as exc:
            parse_tokens(token_data)
        assert any(issue.where == where for issue in exc.value.issues)

    def test_strong_cannot_be_more_opaque_than_discreet(self, token_data: dict[str, Any]) -> None:
        token_data["modes"]["glass"]["opacity_strong"]["view"] = 1.0
        token_data["modes"]["glass"]["opacity"]["view"] = 0.9
        with pytest.raises(ValidationError, match=r"opacity_strong\.view"):
            parse_tokens(token_data)

    def test_solid_has_no_level(self, token_data: dict[str, Any]) -> None:
        token_data["modes"]["solid"]["level"] = 0.5
        with pytest.raises(ValidationError, match=r"modes\.solid\.level: chave desconhecida"):
            parse_tokens(token_data)

    def test_user_can_set_level_by_override(self, token_data: dict[str, Any]) -> None:
        merged = merge_overrides(token_data, {"modes": {"glass": {"level": 1.0}}})
        assert parse_tokens(merged).modes["glass"].level == 1.0


@pytest.mark.parametrize(
    ("section", "key", "value", "message"),
    [
        ("dock", "position", "top", "bottom, left, right"),
        ("dock", "icon_size", 200, "entre 24 e 96"),
        ("dock", "icon_size", True, "entre 24 e 96"),
        ("dock", "visibility", "sempre", "always, dodge, autohide"),
        ("dock", "apps", [], "1 a 24 atalhos"),
        ("dock", "apps", ["firefox"], "atalho inválido"),
        ("dock", "apps", ["applications:../x.desktop"], "atalho inválido"),
        ("dock", "apps", ["preferred://browser", "preferred://browser"], "repetidos"),
        ("topbar", "launcher_label", "linha\nquebrada", "texto curto"),
        ("topbar", "launcher_label", "x" * 41, "texto curto"),
        ("topbar", "height", 10, "entre 24 e 64"),
        ("desktop", "widgets", "sim", "true ou false"),
    ],
)
def test_layout_values_are_validated(
    token_data: dict[str, Any], section: str, key: str, value: Any, message: str
) -> None:
    token_data["layout"][section][key] = value
    with pytest.raises(ValidationError, match=message) as exc:
        parse_tokens(token_data)
    assert [issue.where for issue in exc.value.issues] == [f"layout.{section}.{key}"]


def test_layout_can_be_changed_by_overrides(token_data: dict[str, Any]) -> None:
    merged = merge_overrides(token_data, {"layout": {"dock": {"position": "left"}}})
    assert parse_tokens(merged).values["layout.dock.position"] == "left"


def test_card_padding_cannot_be_smaller_than_the_frame(token_data: dict[str, Any]) -> None:
    token_data["geometry"]["card_padding"] = token_data["geometry"]["frame_padding"] - 1
    with pytest.raises(ValidationError) as caught:
        parse_tokens(token_data)
    assert [issue.where for issue in caught.value.issues] == ["geometry.card_padding"]
