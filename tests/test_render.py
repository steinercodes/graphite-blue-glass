import pytest

from matiz.color import Color
from matiz.errors import ValidationError
from matiz.render import render

NS: dict[str, object] = {
    "c": Color(1, 2, 3),
    "n": 0.9,
    "i": 12,
    "b": True,
    "t": "Graphite",
    "bad": "a\nb",
}


def test_all_filters() -> None:
    template = "rgb={{ c | rgb }} hex={{c|hex}} num={{ n | num }} int={{ i | int }} b={{ b | bool }} t={{ t | text }}\n"
    assert render(template, NS, "t") == "rgb=1,2,3 hex=#010203 num=0.9 int=12 b=true t=Graphite\n"


@pytest.mark.parametrize(("value", "expected"), [(1.0, "1"), (0.0, "0"), (0.875, "0.875"), (0.12345, "0.1235")])
def test_num_formatting_is_stable(value: float, expected: str) -> None:
    assert render("{{ n | num }}", {"n": value}, "t") == expected


@pytest.mark.parametrize(
    ("template", "message"),
    [
        ("{{ missing | rgb }}", "token inexistente"),
        ("{{ c }}", "sem filtro"),
        ("{{ c | upper }}", "filtro desconhecido"),
        ("{{ t | rgb }}", "exige uma cor"),
        ("{{ b | num }}", "exige um número"),
        ("{{ bad | text }}", "quebra de linha"),
        ("{{ c | json }}", "exige texto, número, booleano ou lista"),
        ("x={{ c | rgb", "malformado"),
        ("x= c | rgb }}", "malformado"),
    ],
)
def test_errors(template: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        render(template, NS, "t")


def test_errors_carry_line_numbers() -> None:
    with pytest.raises(ValidationError) as exc:
        render("ok\n{{ missing | rgb }}\nok\n{{ c | nope }}\n", NS, "src/x.in")
    assert [issue.where for issue in exc.value.issues] == ["src/x.in:2", "src/x.in:4"]


def test_preserves_text_without_placeholders() -> None:
    text = "[Section]\nKey=value\n\n# comentário\n"
    assert render(text, NS, "t") == text


def test_json_filter_escapes() -> None:
    assert render('{"a": {{ q | json }}}', {"q": 'diz "oi"'}, "t") == '{"a": "diz \\"oi\\""}'


def test_json_filter_accepts_booleans_and_text_lists() -> None:
    ns = {"b": True, "apps": ["preferred://browser", 'a"b']}
    assert render("{{ b | json }} {{ apps | json }}", ns, "t") == 'true ["preferred://browser", "a\\"b"]'


def test_json_filter_refuses_mixed_lists() -> None:
    with pytest.raises(ValidationError, match="lista de textos"):
        render("{{ x | json }}", {"x": ["a", 1]}, "t")
