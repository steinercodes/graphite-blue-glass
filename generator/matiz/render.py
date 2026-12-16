"""Renderização de templates com marcadores `{{ caminho | filtro }}`.

Os templates não têm lógica: só substituem valores dos tokens. Marcadores
desconhecidos, filtros inexistentes ou tipos incompatíveis são erros, nunca
texto vazio.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping

from matiz import i18n
from matiz.color import Color
from matiz.errors import Issue, ValidationError
from matiz.i18n import _

_PLACEHOLDER = re.compile(r"\{\{\s*(?P<path>[a-z][a-z0-9_.]*)\s*(?:\|\s*(?P<filter>[a-z_]+)\s*)?\}\}")
_STRAY = re.compile(r"\{\{|\}\}")


def _f_rgb(value: object) -> str:
    if not isinstance(value, Color):
        raise TypeError(_("o filtro rgb exige uma cor"))
    return value.kde_rgb


def _f_hex(value: object) -> str:
    if not isinstance(value, Color):
        raise TypeError(_("o filtro hex exige uma cor"))
    return value.hex


def _f_bool(value: object) -> str:
    if not isinstance(value, bool):
        raise TypeError(_("o filtro bool exige true/false"))
    return "true" if value else "false"


def _f_num(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(_("o filtro num exige um número"))
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def _f_int(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(_("o filtro int exige um inteiro"))
    return str(value)


def _f_byte(value: object) -> str:
    """Inteiro de 0 a 255 em dois dígitos hexadecimais (canal alfa em #RRGGBBAA)."""
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
        raise TypeError(_("o filtro byte exige um inteiro de 0 a 255"))
    return f"{value:02X}"


def _f_text(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(_("o filtro text exige um texto"))
    if "\n" in value or "\r" in value:
        raise TypeError(_("texto com quebra de linha não pode ser inserido em uma linha de configuração"))
    return value


def _f_json(value: object) -> str:
    """Literal JSON (também válido em JavaScript): texto, número, booleano ou lista de textos."""
    is_text_list = isinstance(value, list) and all(isinstance(item, str) for item in value)
    if not isinstance(value, (str, int, float, bool)) and not is_text_list:
        raise TypeError(_("o filtro json exige texto, número, booleano ou lista de textos"))
    return json.dumps(value, ensure_ascii=False)


def _f_translations(value: object) -> str:
    """Objeto JSON com o texto em cada idioma (`{"de": ..., "en": ..., "pt": ...}`), dos catálogos de
    i18n/ (ADR 0019); um texto sem tradução (um rótulo trocado no editor) fica igual em todos."""
    if not isinstance(value, str):
        raise TypeError(_("o filtro translations exige um texto"))
    return json.dumps(i18n.all_languages(value, i18n.load_catalogs()), ensure_ascii=False, sort_keys=True)


FILTERS: Mapping[str, Callable[[object], str]] = {
    "rgb": _f_rgb,
    "hex": _f_hex,
    "bool": _f_bool,
    "num": _f_num,
    "int": _f_int,
    "byte": _f_byte,
    "text": _f_text,
    "json": _f_json,
    "translations": _f_translations,
}


def render(template: str, namespace: Mapping[str, object], source: str) -> str:
    """Substitui os marcadores de `template`. `source` identifica o arquivo nos erros.

    Todo marcador precisa de um filtro explícito, para que o formato de saída
    nunca dependa de uma conversão implícita.
    """
    issues: list[Issue] = []
    output: list[str] = []
    for number, line in enumerate(template.splitlines(keepends=True), start=1):
        where = f"{source}:{number}"
        pieces: list[str] = []
        literal_parts: list[str] = []
        last = 0
        for match in _PLACEHOLDER.finditer(line):
            literal_parts.append(line[last : match.start()])
            pieces.append(line[last : match.start()])
            last = match.end()
            path, name = match.group("path"), match.group("filter")
            if name is None:
                issues.append(Issue(where, _("marcador {marker} sem filtro").format(marker=f"{{{{ {path} }}}}")))
                continue
            if name not in FILTERS:
                issues.append(Issue(where, _("filtro desconhecido {name!r}").format(name=name)))
                continue
            if path not in namespace:
                issues.append(Issue(where, _("token inexistente {path!r}").format(path=path)))
                continue
            try:
                pieces.append(FILTERS[name](namespace[path]))
            except TypeError as exc:
                issues.append(Issue(where, f"{path}: {exc}"))
        rest = line[last:]
        literal_parts.append(rest)
        if any(_STRAY.search(part) for part in literal_parts):
            issues.append(Issue(where, _("marcador malformado")))
        pieces.append(rest)
        output.append("".join(pieces))
    if issues:
        raise ValidationError(issues)
    return "".join(output)
