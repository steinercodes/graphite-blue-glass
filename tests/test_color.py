import pytest

from matiz.color import BLACK, WHITE, Color, contrast_ratio


def test_hex_roundtrip() -> None:
    color = Color.from_hex("#788da8")
    assert (color.r, color.g, color.b) == (120, 141, 168)
    assert color.hex == "#788DA8"
    assert color.kde_rgb == "120,141,168"


@pytest.mark.parametrize("text", ["788DA8", "#788DA", "#788DA8FF", "#GGGGGG", "", " #788DA8"])
def test_invalid_hex_is_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="cor inválida"):
        Color.from_hex(text)


@pytest.mark.parametrize("channels", [(-1, 0, 0), (0, 256, 0), (0, 0, True)])
def test_channels_are_validated(channels: tuple[int, int, int]) -> None:
    with pytest.raises(ValueError):
        Color(*channels)


def test_contrast_extremes_and_symmetry() -> None:
    assert contrast_ratio(WHITE, BLACK) == pytest.approx(21.0)
    assert contrast_ratio(WHITE, WHITE) == pytest.approx(1.0)
    a, b = Color.from_hex("#D5D9E1"), Color.from_hex("#151820")
    assert contrast_ratio(a, b) == contrast_ratio(b, a)


def test_contrast_matches_documented_measurements() -> None:
    # Valores registrados em docs/design-system.md.
    assert round(contrast_ratio(Color.from_hex("#D5D9E1"), Color.from_hex("#151820")), 2) == 12.54
    assert round(contrast_ratio(Color.from_hex("#D5D9E1"), Color.from_hex("#788DA8")), 2) == 2.40
    assert round(contrast_ratio(Color.from_hex("#D5D9E1"), Color.from_hex("#4D5F77")), 2) == 4.61


def test_mix_endpoints_and_rounding() -> None:
    a, b = Color(0, 0, 0), Color(255, 255, 255)
    assert a.mix(b, 0.0) == a
    assert a.mix(b, 1.0) == b
    # 127.5 arredonda para cima, de forma determinística.
    assert a.mix(b, 0.5) == Color(128, 128, 128)


def test_mix_rejects_out_of_range() -> None:
    with pytest.raises(ValueError, match=r"fora de 0\.\.1"):
        BLACK.mix(WHITE, 1.5)


def test_over_composites_on_backdrop() -> None:
    surface = Color(0, 0, 0)
    assert surface.over(WHITE, 1.0) == surface
    assert surface.over(WHITE, 0.0) == WHITE
    assert surface.over(WHITE, 0.8) == Color(51, 51, 51)
