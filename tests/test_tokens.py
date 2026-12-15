from pathlib import Path
from typing import Any

import pytest

from gbg.color import Color
from gbg.errors import ValidationError
from gbg.tokens import load_tokens, merge_overrides, parse_tokens
from tests.conftest import TOKENS_FILE


def _messages(exc: pytest.ExceptionInfo[ValidationError]) -> list[str]:
    return [str(issue) for issue in exc.value.issues]


def test_project_tokens_are_valid() -> None:
    tokens = load_tokens(TOKENS_FILE)
    assert tokens.id == "GraphiteBlue"
    assert set(tokens.modes) == {"glass", "solid"}
    assert tokens.modes["solid"].is_opaque
    assert not tokens.modes["glass"].is_opaque
    assert tokens.colors["color.surface.view"] == Color.from_hex("#151820")


def test_references_and_mix_are_resolved(token_data: dict[str, Any]) -> None:
    token_data["palette"]["graphite"] = "#000000"
    token_data["palette"]["obsidian"] = "#646464"
    tokens = parse_tokens(token_data)
    # header -> {color.surface.window} -> mix(obsidian, graphite, 0.6)
    assert tokens.colors["color.surface.header"] == Color(40, 40, 40)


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
        merged = merge_overrides(token_data, {"palette": {"mineral_blue": "#7A8FAA"}})
        assert merged["palette"]["mineral_blue"] == "#7A8FAA"
        assert token_data["palette"]["mineral_blue"] == "#788DA8", "a base não pode ser alterada"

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
        from gbg.validators import contrast

        assert any("texto principal" in str(issue) for issue in contrast.check(tokens))
