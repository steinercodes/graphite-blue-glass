"""Carregamento, sobreposição, validação de esquema e resolução dos tokens.

O `tokens.toml` de cada tema em `themes/` é a fonte única (ADR 0001 e 0018). Esta camada:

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
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any, TypeGuard

from matiz import expr as expr_mod
from matiz.color import Color
from matiz.errors import Issue, ValidationError
from matiz.i18n import _

SCHEMA_VERSION = 1
MODES = ("glass", "solid")

# --- Tipos de folha -------------------------------------------------------

Checker = Callable[[Any], str | None]


def _color(value: Any) -> str | None:
    if not isinstance(value, str):
        return _("deve ser uma expressão de cor em texto (#RRGGBB, {ref} ou mix(...))")
    try:
        expr_mod.parse(value)
    except (expr_mod.ExprError, ValueError) as exc:
        return _("expressão de cor inválida: {error}").format(error=exc)
    return None


def _number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _opacity(value: Any) -> str | None:
    if not _number(value) or not 0.0 <= value <= 1.0:
        return _("deve ser um número entre 0 e 1")
    return None


def _nonneg_int(value: Any) -> str | None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return _("deve ser um inteiro maior ou igual a 0")
    return None


def _pos_int(value: Any) -> str | None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        return _("deve ser um inteiro positivo")
    return None


def _text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return _("deve ser um texto não vazio")
    return None


# Nome de exibição do tema: vai sem escape para metadata.json, QML, INI e o plano do root. Letras
# (inclusive acentuadas), algarismos, espaço e - . ' ( ) +; nada de aspas, barras, < > ou controle.
DISPLAY_NAME = re.compile(r"[^\W_][\w .'()+-]{0,47}")
IDENT = re.compile(r"[A-Z][A-Za-z0-9]{0,47}")


def _display_name(value: Any) -> str | None:
    if not isinstance(value, str) or DISPLAY_NAME.fullmatch(value) is None or value != value.strip():
        return _("deve ter até 48 letras, algarismos, espaços e - . ' ( ) +, começando por letra ou algarismo")
    return None


def _ident(value: Any) -> str | None:
    if not isinstance(value, str) or IDENT.fullmatch(value) is None:
        return _("deve ser um identificador em CamelCase, sem espaços (ex.: Obsidiana)")
    return None


def _bool(value: Any) -> str | None:
    if not isinstance(value, bool):
        return _("deve ser true ou false")
    return None


@dataclass(frozen=True)
class IntRange:
    """Inteiro entre `low` e `high`. Os limites ficam visíveis para o editor."""

    low: int
    high: int

    def __call__(self, value: Any) -> str | None:
        if not isinstance(value, int) or isinstance(value, bool) or not self.low <= value <= self.high:
            return _("deve ser um inteiro entre {low} e {high}").format(low=self.low, high=self.high)
        return None


@dataclass(frozen=True)
class Choice:
    """Um texto entre `options`. As opções ficam visíveis para o editor."""

    options: tuple[str, ...]

    def __call__(self, value: Any) -> str | None:
        if value not in self.options:
            return _("deve ser um de: {options}").format(options=", ".join(self.options))
        return None


def _int_range(low: int, high: int) -> Checker:
    return IntRange(low, high)


def _choice(*options: str) -> Checker:
    return Choice(options)


def _label(value: Any) -> str | None:
    if _text(value) is not None or len(value) > 40 or re.search(r"[\x00-\x1f]", value):
        return _("deve ser um texto curto (até 40 caracteres), sem quebras de linha")
    return None


# Atalho do dock: o app padrão de um tipo ou um .desktop instalado.
_LAUNCHER = re.compile(r"preferred://[a-z]+|applications:[A-Za-z0-9][A-Za-z0-9._-]*\.desktop")


def _launchers(value: Any) -> str | None:
    if not isinstance(value, list) or not value or len(value) > 24:
        return _("deve ser uma lista com 1 a 24 atalhos")
    for item in value:
        if not isinstance(item, str) or _LAUNCHER.fullmatch(item) is None:
            return _("atalho inválido {item!r}: use preferred://<tipo> ou applications:<app>.desktop").format(item=item)
    if len(set(value)) != len(value):
        return _("atalhos repetidos")
    return None


def _schema_version(value: Any) -> str | None:
    if value != SCHEMA_VERSION or isinstance(value, bool):
        return _("versão de esquema não suportada {value!r}; esperado {expected}").format(
            value=value, expected=SCHEMA_VERSION
        )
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
        "panel",
        "card",
        "card_raised",
        "input",
        "active",
    ),
    "text": ("primary", "secondary", "muted", "disabled", "on_accent", "on_selection"),
    "accent": ("base", "text", "deep", "hover", "secondary"),
    "selection": ("background", "background_inactive"),
    "state": ("positive", "neutral", "negative", "link", "visited", "focus", "hover"),
    "border": ("subtle", "strong"),
    "window_button": ("close", "minimize", "maximize"),
    "shadow": ("base",),
    "tint": ("violet", "cyan", "blue", "green", "orange", "pink", "yellow", "red", "brown"),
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

_SOLID_SCHEMA: dict[str, Any] = {
    "blur": _bool,
    "opacity": {key: _opacity for key in OPACITY_KEYS},
}

# Glass: a opacidade de cada superfície é interpolada entre `opacity` (nível 0,
# o mais discreto) e `opacity_strong` (nível 1, o mais translúcido permitido).
# O editor expõe só `level`, limitado a [level_min, level_max] e ao nível
# máximo em que todas as regras de contraste continuam válidas.
_GLASS_SCHEMA: dict[str, Any] = {
    "blur": _bool,
    "level": _opacity,
    "level_min": _opacity,
    "level_max": _opacity,
    "opacity": {key: _opacity for key in OPACITY_KEYS},
    "opacity_strong": {key: _opacity for key in OPACITY_KEYS},
}

SCHEMA: dict[str, Any] = {
    "meta": {"schema": _schema_version, "name": _display_name, "id": _ident},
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
        "frame_padding": _nonneg_int,
        "card_padding": _nonneg_int,
        "shadow_size": _nonneg_int,
    },
    "effects": {"shadow_opacity": _opacity},
    "typography": {
        "ui_family": _text,
        "mono_family": _text,
        "ui_size_pt": _pos_int,
        "small_size_pt": _pos_int,
        "mono_size_pt": _pos_int,
        "title_weight": _int_range(100, 900),
    },
    # Nomes das opções do Breeze e do KWin 6.8.4 (breeze-decoration.kcfg, kwindecorationsettings.kcfg).
    "decoration": {
        "title_alignment": _choice("AlignLeft", "AlignCenter", "AlignCenterFullWidth", "AlignRight"),
        "button_size": _choice("ButtonTiny", "ButtonSmall", "ButtonDefault", "ButtonLarge", "ButtonVeryLarge"),
        "border_size": _choice("None", "NoSides", "Tiny", "Normal", "Large", "VeryLarge"),
        "outline": _bool,
    },
    # Nomes das opções do Dolphin 26.12 (dolphin_*settings.kcfg) e do KXmlGui 6.33 (KToolBar).
    "dolphin": {
        "toolbar_style": _choice("IconOnly", "TextBesideIcon", "TextUnderIcon", "TextOnly"),
        "status_bar": _choice("Small", "FullWidth", "Disabled"),
        "label_lines": _int_range(1, 5),
        "icon_size": _int_range(16, 256),
    },
    "layout": {
        "topbar": {"height": _int_range(24, 64), "launcher_label": _label},
        "dock": {
            "position": _choice("bottom", "left", "right"),
            "icon_size": _int_range(24, 96),
            "visibility": _choice("always", "dodge", "autohide"),
            "apps": _launchers,
        },
        "desktop": {"widgets": _bool},
    },
    "modes": {"glass": _GLASS_SCHEMA, "solid": _SOLID_SCHEMA},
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
    """Material de um modo. `opacity` já é o valor efetivo no nível atual."""

    name: str
    blur: bool
    opacity: Mapping[str, float]
    level: float | None = None
    level_min: float | None = None
    level_max: float | None = None
    opacity_discreet: Mapping[str, float] | None = None
    opacity_strong: Mapping[str, float] | None = None

    def at_level(self, level: float) -> Mode:
        """Este modo com outro nível de Glass. Levanta ValueError fora da faixa."""
        if self.level is None or self.opacity_discreet is None or self.opacity_strong is None:
            raise ValueError(_("o modo {mode} não tem nível ajustável").format(mode=self.name))
        assert self.level_min is not None and self.level_max is not None
        if not self.level_min <= level <= self.level_max:
            raise ValueError(
                _("nível {level} fora da faixa {low}..{high}").format(
                    level=level, low=self.level_min, high=self.level_max
                )
            )
        return replace(
            self,
            level=level,
            opacity=MappingProxyType(glass_opacity(self.opacity_discreet, self.opacity_strong, level)),
        )

    @property
    def title(self) -> str:
        return self.name.capitalize()

    @property
    def is_opaque(self) -> bool:
        return all(value == 1.0 for value in self.opacity.values())


def glass_opacity(discreet: Mapping[str, float], strong: Mapping[str, float], level: float) -> dict[str, float]:
    """Interpola as opacidades no `level` (0..1), arredondando a 3 casas para ser determinístico."""
    return {key: int((discreet[key] + (strong[key] - discreet[key]) * level) * 1000 + 0.5) / 1000 for key in discreet}


@dataclass(frozen=True)
class Tokens:
    """Tokens validados e resolvidos. Imutável."""

    name: str
    id: str
    colors: Mapping[str, Color]
    values: Mapping[str, str | int | float | bool]
    modes: Mapping[str, Mode]
    contrast: tuple[ContrastRule, ...]

    def with_glass_level(self, level: float) -> Tokens:
        """Cópia destes tokens com outro nível de Glass (para prévia e busca do máximo seguro)."""
        modes = dict(self.modes)
        modes["glass"] = modes["glass"].at_level(level)
        return replace(self, modes=MappingProxyType(modes))

    def namespace(self, mode: str) -> dict[str, object]:
        """Todos os valores disponíveis aos templates para um modo."""
        if mode not in self.modes:
            raise KeyError(_("modo desconhecido {mode!r}").format(mode=mode))
        current = self.modes[mode]
        ns: dict[str, object] = {}
        ns.update(self.colors)
        ns.update(self.values)
        ns["mode.name"] = current.name
        ns["mode.title"] = current.title
        ns["mode.blur"] = current.blur
        for key, value in current.opacity.items():
            ns[f"mode.opacity.{key}"] = value
            ns[f"mode.alpha.{key}"] = int(value * 255 + 0.5)
        return ns


# --- Validação de estrutura -------------------------------------------------


def checker_for(path: str) -> Checker | None:
    """A verificação de uma folha do esquema pelo caminho com pontos; None se não for folha."""
    node: Any = SCHEMA
    for part in path.split("."):
        if not isinstance(node, dict):
            return None
        node = node.get(part, node.get(WILDCARD))
        if node is None:
            return None
    return None if isinstance(node, dict) else node


def is_color(checker: Checker | None) -> bool:
    return checker is _color


def is_opacity(checker: Checker | None) -> bool:
    return checker is _opacity


def _check_table(data: Any, schema: Mapping[str, Any], where: str, issues: list[Issue]) -> None:
    if not isinstance(data, dict):
        issues.append(Issue(where or _("<raiz>"), _("deve ser uma tabela")))
        return
    if WILDCARD in schema:
        if not data:
            issues.append(Issue(where, _("não pode ser vazia")))
        for key, value in data.items():
            if re.fullmatch(r"[a-z][a-z0-9_]*", key) is None:
                issues.append(Issue(f"{where}.{key}", _("nome inválido: use minúsculas, dígitos e _")))
            _check_value(value, schema[WILDCARD], f"{where}.{key}", issues)
        return
    for key in sorted(set(data) - set(schema)):
        issues.append(Issue(f"{where}.{key}" if where else key, _("chave desconhecida")))
    for key, sub in schema.items():
        path = f"{where}.{key}" if where else key
        if key not in data:
            issues.append(Issue(path, _("obrigatório e ausente")))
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
        issues.append(Issue("contrast", _("deve ser uma lista não vazia de [[contrast]]")))
        return rules
    allowed = {"fg", "bg", "min", "surface", "label"}
    for index, item in enumerate(data):
        where = f"contrast[{index}]"
        if not isinstance(item, dict):
            issues.append(Issue(where, _("deve ser uma tabela")))
            continue
        for key in sorted(set(item) - allowed):
            issues.append(Issue(f"{where}.{key}", _("chave desconhecida")))
        fg, bg, minimum = item.get("fg"), item.get("bg"), item.get("min")
        surface, label = item.get("surface"), item.get("label")
        ok = True
        for key, value in (("fg", fg), ("bg", bg)):
            if not isinstance(value, str) or re.fullmatch(expr_mod.PATH_PATTERN, value) is None:
                issues.append(Issue(f"{where}.{key}", _("deve ser o caminho de um token de cor")))
                ok = False
        min_value = float(minimum) if _number(minimum) else math.nan
        if not 1.0 <= min_value <= 21.0:
            issues.append(Issue(f"{where}.min", _("deve ser um número entre 1 e 21")))
            ok = False
        if surface is not None and surface not in OPACITY_KEYS:
            issues.append(
                Issue(f"{where}.surface", _("deve ser uma de {options}").format(options=", ".join(OPACITY_KEYS)))
            )
            ok = False
        if label is not None and _text(label) is not None:
            issues.append(Issue(f"{where}.label", _("deve ser um texto não vazio")))
            ok = False
        if ok:
            assert isinstance(fg, str) and isinstance(bg, str)
            rules.append(
                ContrastRule(
                    fg=fg,
                    bg=bg,
                    minimum=min_value,
                    surface=surface,
                    label=label if isinstance(label, str) else _("{fg} sobre {bg}").format(fg=fg, bg=bg),
                )
            )
    return rules


def _check_mode_rules(modes: Mapping[str, Any], issues: list[Issue]) -> None:
    solid = modes.get("solid")
    if isinstance(solid, dict):
        if solid.get("blur") is True:
            issues.append(Issue("modes.solid.blur", _("o modo Solid não usa blur")))
        opacity = solid.get("opacity")
        if isinstance(opacity, dict):
            for key, value in opacity.items():
                if _number(value) and value != 1.0:
                    issues.append(Issue(f"modes.solid.opacity.{key}", _("o modo Solid deve ser opaco (1.0)")))
    glass = modes.get("glass")
    if isinstance(glass, dict):
        low, level, high = glass.get("level_min"), glass.get("level"), glass.get("level_max")
        if _number(low) and _number(high) and not low < high:
            issues.append(Issue("modes.glass.level_min", _("deve ser menor que level_max")))
        if _number(low) and _number(high) and _number(level) and not low <= level <= high:
            issues.append(
                Issue(
                    "modes.glass.level",
                    _("deve estar entre level_min ({low}) e level_max ({high})").format(low=low, high=high),
                )
            )
        discreet, strong = glass.get("opacity"), glass.get("opacity_strong")
        if isinstance(discreet, dict) and isinstance(strong, dict):
            for key, value in strong.items():
                base = discreet.get(key)
                if _number(value) and _number(base) and value > base:
                    issues.append(
                        Issue(
                            f"modes.glass.opacity_strong.{key}",
                            _("não pode ser mais opaco que opacity.{key} ({base})").format(key=key, base=base),
                        )
                    )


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
            issues.append(Issue(path, _("referência circular: {cycle}").format(cycle=cycle)))
            failed.add(path)
            return None
        node = parsed[path]
        for ref in sorted(expr_mod.references(node)):
            if ref not in parsed:
                issues.append(Issue(path, _("referência a token de cor inexistente {ref}").format(ref=f"{{{ref}}}")))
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
            issues.append(Issue(f"overrides.{key}", _("não pode ser alterado por sobreposição")))

    def merge(target: dict[str, Any], patch: Mapping[str, Any], schema: Mapping[str, Any], where: str) -> None:
        for key, value in patch.items():
            path = f"{where}.{key}" if where else key
            sub = schema.get(key, schema.get(WILDCARD))
            if sub is None or (key not in target and WILDCARD not in schema):
                issues.append(Issue(f"overrides.{path}", _("chave desconhecida")))
                continue
            if isinstance(sub, dict):
                if not isinstance(value, dict) or not isinstance(target.get(key), dict):
                    issues.append(Issue(f"overrides.{path}", _("deve ser uma tabela")))
                    continue
                merge(target[key], value, sub, path)
            elif isinstance(value, dict):
                issues.append(Issue(f"overrides.{path}", _("deve ser um valor, não uma tabela")))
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


def _check_geometry(geometry: Mapping[str, Any], issues: list[Issue]) -> None:
    frame, card = geometry.get("frame_padding"), geometry.get("card_padding")
    if isinstance(frame, int) and isinstance(card, int) and card < frame:
        # O cartão do Plasma já recua o conteúdo em frame_padding; o widget só pode somar.
        issues.append(
            Issue("geometry.card_padding", _("deve ser pelo menos frame_padding ({frame})").format(frame=frame))
        )


def parse_tokens(data: Mapping[str, Any]) -> Tokens:
    """Valida e resolve tokens já lidos. Levanta `ValidationError`."""
    issues: list[Issue] = []
    structural = {key: value for key, value in data.items() if key != "contrast"}
    _check_table(structural, SCHEMA, "", issues)
    rules = _check_contrast_rules(data.get("contrast"), issues)
    modes_raw = data.get("modes")
    if isinstance(modes_raw, dict):
        _check_mode_rules(modes_raw, issues)
    if isinstance(data.get("geometry"), dict):
        _check_geometry(data["geometry"], issues)
    if issues:
        raise ValidationError(issues)

    flat = _flatten(structural)
    color_paths = _color_paths(SCHEMA, structural)
    colors = _resolve_colors({path: flat[path] for path in color_paths}, issues)
    for rule_index, rule in enumerate(rules):
        for key, path in (("fg", rule.fg), ("bg", rule.bg)):
            if path not in color_paths:
                issues.append(
                    Issue(f"contrast[{rule_index}].{key}", _("token de cor inexistente {path!r}").format(path=path))
                )
    if issues:
        raise ValidationError(issues)

    values = {
        path: value
        for path, value in flat.items()
        if path not in color_paths and not path.startswith(("modes.", "meta.schema"))
    }
    solid_raw, glass_raw = data["modes"]["solid"], data["modes"]["glass"]
    discreet = {k: float(v) for k, v in glass_raw["opacity"].items()}
    strong = {k: float(v) for k, v in glass_raw["opacity_strong"].items()}
    level = float(glass_raw["level"])
    modes = {
        "glass": Mode(
            name="glass",
            blur=bool(glass_raw["blur"]),
            opacity=MappingProxyType(glass_opacity(discreet, strong, level)),
            level=level,
            level_min=float(glass_raw["level_min"]),
            level_max=float(glass_raw["level_max"]),
            opacity_discreet=MappingProxyType(discreet),
            opacity_strong=MappingProxyType(strong),
        ),
        "solid": Mode(
            name="solid",
            blur=bool(solid_raw["blur"]),
            opacity=MappingProxyType({k: float(v) for k, v in solid_raw["opacity"].items()}),
        ),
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
        raise ValidationError([Issue(str(path), _("arquivo não encontrado"))]) from None
    except tomllib.TOMLDecodeError as exc:
        raise ValidationError([Issue(str(path), _("TOML inválido: {error}").format(error=exc))]) from None
    except UnicodeDecodeError as exc:
        raise ValidationError([Issue(str(path), _("não é UTF-8 válido: {error}").format(error=exc))]) from None


def load_tokens(path: Path, overrides: Path | None = None) -> Tokens:
    """Carrega tokens de `path`, aplicando a sobreposição `overrides` se houver."""
    data = read_toml(path)
    if overrides is not None:
        data = merge_overrides(data, read_toml(overrides))
    return parse_tokens(data)
