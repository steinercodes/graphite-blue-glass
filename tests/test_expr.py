import pytest

from matiz.color import Color
from matiz.expr import ExprError, Literal, Mix, Ref, evaluate, parse, references


def test_parse_literal_ref_and_nested_mix() -> None:
    assert parse("#151820") == Literal(Color(0x15, 0x18, 0x20))
    assert parse("{palette.obsidian}") == Ref("palette.obsidian")
    tree = parse("mix({a.b}, mix(#000000, {c}, 0.25), 1)")
    assert isinstance(tree, Mix)
    assert tree.amount == 1.0
    assert references(tree) == {"a.b", "c"}


def test_whitespace_is_tolerated() -> None:
    assert parse("  mix( {a} ,#FFFFFF , 0.5 )  ") == Mix(Ref("a"), Literal(Color(255, 255, 255)), 0.5)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "vazia"),
        ("mix({a}, {b})", "esperado"),
        ("mix({a}, {b}, 2)", "fora de 0..1"),
        ("lighten({a}, 0.1)", "função desconhecida"),
        ("{a} {b}", "conteúdo extra"),
        ("{Palette.X}", "trecho inesperado"),
        ("mix({a}, {b}, {c})", "número"),
        ("mix({a}, {b}, 0.5", "incompleta"),
    ],
)
def test_malformed_expressions(text: str, message: str) -> None:
    with pytest.raises(ExprError, match=message):
        parse(text)


def test_evaluate_uses_lookup() -> None:
    colors = {"a": Color(0, 0, 0), "b": Color(200, 100, 0)}
    assert evaluate(parse("mix({a}, {b}, 0.5)"), colors.__getitem__) == Color(100, 50, 0)
