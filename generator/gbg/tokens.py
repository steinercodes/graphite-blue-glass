"""Carregamento, sobreposição, validação de esquema e resolução dos tokens.

O arquivo `palette/tokens.toml` é a fonte única (ADR 0001). Esta camada:

1. lê o TOML e, opcionalmente, uma sobreposição do usuário;
2. valida o esquema inteiro, acumulando todos os problemas;
3. resolve as expressões de cor, detectando referências inexistentes e ciclos;
4. devolve um `Tokens` imutável, que é a única entrada do gerador.
"""

from __future__ import annotations

import math
import re
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, TypeGuard

from gbg import expr as expr_mod
from gbg.color import Color
from gbg.errors import Issue, ValidationError

SCHEMA_VERSION = 1
MODES = ("glass", "solid")

# --- Tipos de folha -------------------------------------------------------

Checker = Callable[[Any], str | None]


def _color(value: Any) -> str | None:
    if not isinstance(value, str):
        return "deve ser uma expressão de cor em texto (#RRGGBB, {ref} ou mix(...))"
    try:
        expr_mod.parse(value)
    except (expr_mod.ExprError, ValueError) as exc:
        return f"expressão de cor inválida: {exc}"
    return None


def _number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _opacity(value: Any) -> str | None:
    if not _number(value) or not 0.0 <= value <= 1.0:
        return "deve ser um número entre 0 e 1"
    return None


def _nonneg_int(value: Any) -> str | None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return "deve ser um inteiro maior ou igual a 0"
    return None


def _pos_int(value: Any) -> str | None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        return "deve ser um inteiro positivo"
    return None


def _text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return "deve ser um texto não vazio"
    return None


def _ident(value: Any) -> str | None:
    if not isinstance(value, str) or re.fullmatch(r"[A-Z][A-Za-z0-9]*", value) is None:
        return "deve ser um identificador em CamelCase, sem espaços (ex.: GraphiteBlue)"
    return None


def _bool(value: Any) -> str | None:
    if not isinstance(value, bool):
        return "deve ser true ou false"
    return None


def _schema_version(value: Any) -> str | None:
    if value != SCHEMA_VERSION or isinstance(value, bool):
        return f"versão de esquema não suportada {value!r}; esperado {SCHEMA_VERSION}"
    return None


# --- Esquema ----------------------------------------------------------------

WILDCARD = "*"

COLOR_ROLES: dict[str, tuple[str, ...]] = {
    "surface": (
        "view",
        "view_alt",
        "window",
        "window_alt",
        "header",
        "header_inactive",
        "button",
        "button_alt",
        "tooltip",
        "complementary",
    ),
    "text": ("primary", "secondary", "disabled", "on_accent", "on_selection"),
    "accent": ("base", "text", "deep", "hover", "secondary"),
    "selection": ("background", "background_inactive"),
    "state": ("positive", "neutral", "negative", "link", "visited", "focus", "hover"),
    "border": ("subtle", "strong"),
    "window_button": ("close", "minimize", "maximize"),
}
ANSI_NAMES = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")
TERMINAL_KEYS = (
    "background",
    "background_intense",
    "background_faint",
    "foreground",
    "foreground_intense",
    "foreground_faint",
)
OPACITY_KEYS = ("window", "view", "header", "sidebar", "panel", "popup", "tooltip", "terminal")

_MODE_SCHEMA: dict[str, Any] = {
    "blur": _bool,
    "opacity": {key: _opacity for key in OPACITY_KEYS},
}

SCHEMA: dict[str, Any] = {
    "meta": {"schema": _schema_version, "name": _text, "id": _ident},
    "palette": {WILDCARD: _color},
    "color": {group: {role: _color for role in roles} for group, roles in COLOR_ROLES.items()},
    "ansi": {variant: {name: _color for name in ANSI_NAMES} for variant in ("normal", "bright", "faint")},
    "terminal": {key: _color for key in TERMINAL_KEYS},
    "geometry": {
        "radius_small": _nonneg_int,
        "radius_medium": _nonneg_int,
        "radius_large": _nonneg_int,
        "radius_window": _nonneg_int,
        "border_width": _nonneg_int,
        "spacing_unit": _pos_int,
        "control_height": _pos_int,
        "titlebar_height": _pos_int,
        "window_button_size": _pos_int,
    },
    "typography": {
        "ui_family": _text,
        "mono_family": _text,
        "ui_size_pt": _pos_int,
        "small_size_pt": _pos_int,
        "mono_size_pt": _pos_int,
    },
    "modes": {mode: _MODE_SCHEMA for mode in MODES},
}

# Seções que a sobreposição do usuário não pode alterar: a política de
# contraste e a identidade do tema são do projeto (docs/editor.md).
OVERRIDE_FORBIDDEN = ("meta", "contrast")

# --- Modelo resolvido -------------------------------------------------------


@dataclass(frozen=True)
class ContrastRule:
    """Requisito de contraste entre dois tokens de cor."""

    fg: str
    bg: str
    minimum: float
    surface: str | None
    label: str


@dataclass(frozen=True)
class Mode:
    name: str
    blur: bool
    opacity: Mapping[str, float]

    @property
    def title(self) -> str:
        return self.name.capitalize()

    @property
    def is_opaque(self) -> bool:
        return all(value == 1.0 for value in self.opacity.values())


@dataclass(frozen=True)
class Tokens:
    """Tokens validados e resolvidos. Imutável."""

    name: str
    id: str
    colors: Mapping[str, Color]
    values: Mapping[str, str | int | float | bool]
    modes: Mapping[str, Mode]
    contrast: tuple[ContrastRule, ...]

    def namespace(self, mode: str) -> dict[str, object]:
        """Todos os valores disponíveis aos templates para um modo."""
        if mode not in self.modes:
            raise KeyError(f"modo desconhecido {mode!r}")
        current = self.modes[mode]
        ns: dict[str, object] = {}
        ns.update(self.colors)
        ns.update(self.values)
        ns["mode.name"] = current.name
        ns["mode.title"] = current.title
        ns["mode.blur"] = current.blur
        for key, value in current.opacity.items():
            ns[f"mode.opacity.{key}"] = value
        return ns


# --- Validação de estrutura -------------------------------------------------


def _check_table(data: Any, schema: Mapping[str, Any], where: str, issues: list[Issue]) -> None:
    if not isinstance(data, dict):
        issues.append(Issue(where or "<raiz>", "deve ser uma tabela"))
        return
    if WILDCARD in schema:
        if not data:
            issues.append(Issue(where, "não pode ser vazia"))
        for key, value in data.items():
            if re.fullmatch(r"[a-z][a-z0-9_]*", key) is None:
                issues.append(Issue(f"{where}.{key}", "nome inválido: use minúsculas, dígitos e _"))
            _check_value(value, schema[WILDCARD], f"{where}.{key}", issues)
        return
    for key in sorted(set(data) - set(schema)):
        issues.append(Issue(f"{where}.{key}" if where else key, "chave desconhecida"))
    for key, sub in schema.items():
        path = f"{where}.{key}" if where else key
        if key not in data:
            issues.append(Issue(path, "obrigatório e ausente"))
            continue
        _check_value(data[key], sub, path, issues)


def _check_value(value: Any, schema: Any, where: str, issues: list[Issue]) -> None:
    if isinstance(schema, dict):
        _check_table(value, schema, where, issues)
        return
    problem = schema(value)
    if problem is not None:
        issues.append(Issue(where, problem))


def _check_contrast_rules(data: Any, issues: list[Issue]) -> list[ContrastRule]:
    rules: list[ContrastRule] = []
    if not isinstance(data, list) or not data:
        issues.append(Issue("contrast", "deve ser uma lista não vazia de [[contrast]]"))
        return rules
    allowed = {"fg", "bg", "min", "surface", "label"}
    for index, item in enumerate(data):
        where = f"contrast[{index}]"
        if not isinstance(item, dict):
            issues.append(Issue(where, "deve ser uma tabela"))
            continue
        for key in sorted(set(item) - allowed):
            issues.append(Issue(f"{where}.{key}", "chave desconhecida"))
        fg, bg, minimum = item.get("fg"), item.get("bg"), item.get("min")
        surface, label = item.get("surface"), item.get("label")
        ok = True
        for key, value in (("fg", fg), ("bg", bg)):
            if not isinstance(value, str) or re.fullmatch(expr_mod.PATH_PATTERN, value) is None:
                issues.append(Issue(f"{where}.{key}", "deve ser o caminho de um token de cor"))
                ok = False
        min_value = float(minimum) if _number(minimum) else math.nan
        if not 1.0 <= min_value <= 21.0:
            issues.append(Issue(f"{where}.min", "deve ser um número entre 1 e 21"))
            ok = False
        if surface is not None and surface not in OPACITY_KEYS:
            issues.append(Issue(f"{where}.surface", f"deve ser uma de {', '.join(OPACITY_KEYS)}"))
            ok = False
        if label is not None and _text(label) is not None:
            issues.append(Issue(f"{where}.label", "deve ser um texto não vazio"))
            ok = False
        if ok:
            assert isinstance(fg, str) and isinstance(bg, str)
            rules.append(
                ContrastRule(
                    fg=fg,
                    bg=bg,
                    minimum=min_value,
                    surface=surface,
                    label=label if isinstance(label, str) else f"{fg} sobre {bg}",
                )
            )
    return rules


def _check_mode_rules(modes: Mapping[str, Any], issues: list[Issue]) -> None:
    solid = modes.get("solid")
    if isinstance(solid, dict):
        if solid.get("blur") is True:
            issues.append(Issue("modes.solid.blur", "o modo Solid não usa blur"))
        opacity = solid.get("opacity")
        if isinstance(opacity, dict):
            for key, value in opacity.items():
                if _number(value) and value != 1.0:
                    issues.append(Issue(f"modes.solid.opacity.{key}", "o modo Solid deve ser opaco (1.0)"))


# --- Resolução --------------------------------------------------------------


def _flatten(data: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten(value, path))
        else:
            flat[path] = value
    return flat


def _color_paths(schema: Mapping[str, Any], data: Mapping[str, Any], prefix: str = "") -> set[str]:
    paths: set[str] = set()
    for key, sub in schema.items():
        if key == WILDCARD:
            for data_key in data:
                if sub is _color:
                    paths.add(f"{prefix}.{data_key}")
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(sub, dict):
            child = data.get(key)
            if isinstance(child, dict):
                paths |= _color_paths(sub, child, path)
        elif sub is _color:
            paths.add(path)
    return paths


def _resolve_colors(raw: Mapping[str, str], issues: list[Issue]) -> dict[str, Color]:
    parsed = {path: expr_mod.parse(text) for path, text in raw.items()}
    resolved: dict[str, Color] = {}
    failed: set[str] = set()

    def visit(path: str, stack: tuple[str, ...]) -> Color | None:
        if path in resolved:
            return resolved[path]
        if path in failed:
            return None
        if path in stack:
            cycle = " -> ".join((*stack[stack.index(path) :], path))
            issues.append(Issue(path, f"referência circular: {cycle}"))
            failed.add(path)
            return None
        node = parsed[path]
        for ref in sorted(expr_mod.references(node)):
            if ref not in parsed:
                issues.append(Issue(path, f"referência a token de cor inexistente {{{ref}}}"))
                failed.add(path)
                return None
        children: dict[str, Color] = {}
        for ref in sorted(expr_mod.references(node)):
            color = visit(ref, (*stack, path))
            if color is None:
                failed.add(path)
                return None
            children[ref] = color
        color = expr_mod.evaluate(node, children.__getitem__)
        resolved[path] = color
        return color

    for path in sorted(parsed):
        visit(path, ())
    return resolved


# --- Sobreposição ------------------------------------------------------------


def merge_overrides(base: Mapping[str, Any], overlay: Mapping[str, Any]) -> dict[str, Any]:
    """Aplica a sobreposição do usuário sobre os padrões do projeto.

    A sobreposição só pode substituir folhas existentes (ou acrescentar cores em
    `palette`). Qualquer chave desconhecida ou mudança de estrutura é recusada
    por inteiro, nunca aplicada em parte.
    """
    issues: list[Issue] = []
    for key in OVERRIDE_FORBIDDEN:
        if key in overlay:
            issues.append(Issue(f"overrides.{key}", "não pode ser alterado por sobreposição"))

    def merge(target: dict[str, Any], patch: Mapping[str, Any], schema: Mapping[str, Any], where: str) -> None:
        for key, value in patch.items():
            path = f"{where}.{key}" if where else key
            sub = schema.get(key, schema.get(WILDCARD))
            if sub is None or (key not in target and WILDCARD not in schema):
                issues.append(Issue(f"overrides.{path}", "chave desconhecida"))
                continue
            if isinstance(sub, dict):
                if not isinstance(value, dict) or not isinstance(target.get(key), dict):
                    issues.append(Issue(f"overrides.{path}", "deve ser uma tabela"))
                    continue
                merge(target[key], value, sub, path)
            elif isinstance(value, dict):
                issues.append(Issue(f"overrides.{path}", "deve ser um valor, não uma tabela"))
            else:
                target[key] = value

    result: dict[str, Any] = _deep_copy(dict(base))
    merge(result, {k: v for k, v in overlay.items() if k not in OVERRIDE_FORBIDDEN}, SCHEMA, "")
    if issues:
        raise ValidationError(issues)
    return result


def _deep_copy(data: Any) -> Any:
    if isinstance(data, dict):
        return {key: _deep_copy(value) for key, value in data.items()}
    if isinstance(data, list):
        return [_deep_copy(value) for value in data]
    return data


# --- Entrada pública ----------------------------------------------------------


def parse_tokens(data: Mapping[str, Any]) -> Tokens:
    """Valida e resolve tokens já lidos. Levanta `ValidationError`."""
    issues: list[Issue] = []
    structural = {key: value for key, value in data.items() if key != "contrast"}
    _check_table(structural, SCHEMA, "", issues)
    rules = _check_contrast_rules(data.get("contrast"), issues)
    modes_raw = data.get("modes")
    if isinstance(modes_raw, dict):
        _check_mode_rules(modes_raw, issues)
    if issues:
        raise ValidationError(issues)

    flat = _flatten(structural)
    color_paths = _color_paths(SCHEMA, structural)
    colors = _resolve_colors({path: flat[path] for path in color_paths}, issues)
    for rule_index, rule in enumerate(rules):
        for key, path in (("fg", rule.fg), ("bg", rule.bg)):
            if path not in color_paths:
                issues.append(Issue(f"contrast[{rule_index}].{key}", f"token de cor inexistente {path!r}"))
    if issues:
        raise ValidationError(issues)

    values = {
        path: value
        for path, value in flat.items()
        if path not in color_paths and not path.startswith(("modes.", "meta.schema"))
    }
    modes = {
        name: Mode(
            name=name,
            blur=bool(data["modes"][name]["blur"]),
            opacity=MappingProxyType({k: float(v) for k, v in data["modes"][name]["opacity"].items()}),
        )
        for name in MODES
    }
    return Tokens(
        name=data["meta"]["name"],
        id=data["meta"]["id"],
        colors=MappingProxyType(dict(sorted(colors.items()))),
        values=MappingProxyType(dict(sorted(values.items()))),
        modes=MappingProxyType(modes),
        contrast=tuple(rules),
    )


def read_toml(path: Path) -> dict[str, Any]:
    """Lê um TOML convertendo erros de leitura em `ValidationError` com contexto."""
    try:
        with path.open("rb") as handle:
            data: dict[str, Any] = tomllib.load(handle)
            return data
    except FileNotFoundError:
        raise ValidationError([Issue(str(path), "arquivo não encontrado")]) from None
    except tomllib.TOMLDecodeError as exc:
        raise ValidationError([Issue(str(path), f"TOML inválido: {exc}")]) from None
    except UnicodeDecodeError as exc:
        raise ValidationError([Issue(str(path), f"não é UTF-8 válido: {exc}")]) from None


def load_tokens(path: Path, overrides: Path | None = None) -> Tokens:
    """Carrega tokens de `path`, aplicando a sobreposição `overrides` se houver."""
    data = read_toml(path)
    if overrides is not None:
        data = merge_overrides(data, read_toml(overrides))
    return parse_tokens(data)
