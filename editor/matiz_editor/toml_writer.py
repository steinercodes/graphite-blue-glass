"""Gravação de TOML para a sobreposição do usuário.

A biblioteca padrão só lê TOML (`tomllib`). A sobreposição tem só tabelas,
textos, números, booleanos e listas desses valores, então um escritor pequeno
basta. O resultado é determinístico: chaves em ordem alfabética.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any

_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")
_ESCAPES = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}


def _key(name: str) -> str:
    return name if _BARE_KEY.fullmatch(name) else _string(name)


def _string(text: str) -> str:
    out = []
    for char in text:
        if char in _ESCAPES:
            out.append(_ESCAPES[char])
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append(f"\\u{ord(char):04x}")
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def _value(value: Any, where: str) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{where}: número não finito não pode ser gravado")
        return repr(value)
    if isinstance(value, str):
        return _string(value)
    if isinstance(value, list):
        return "[" + ", ".join(_value(item, f"{where}[]") for item in value) + "]"
    raise TypeError(f"{where}: tipo não suportado na sobreposição: {type(value).__name__}")


def dumps(data: Mapping[str, Any]) -> str:
    """TOML de uma tabela aninhada. Tabelas vazias são omitidas."""
    lines: list[str] = []

    def table(current: Mapping[str, Any], path: list[str]) -> None:
        scalars = [(k, v) for k, v in sorted(current.items()) if not isinstance(v, Mapping)]
        tables = [(k, v) for k, v in sorted(current.items()) if isinstance(v, Mapping)]
        if scalars and path:
            if lines:
                lines.append("")
            lines.append("[" + ".".join(_key(part) for part in path) + "]")
        for name, value in scalars:
            lines.append(f"{_key(name)} = {_value(value, '.'.join([*path, name]))}")
        for name, value in tables:
            table(value, [*path, name])

    table(data, [])
    return "\n".join(lines) + "\n" if lines else ""
