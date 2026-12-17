"""Sessão de edição: padrões do projeto + sobreposição do usuário (docs/editor.md).

Toda a lógica do editor fica aqui, sem interface gráfica: valores editáveis,
validação pela mesma biblioteca da CLI, contraste, faixa segura do Glass,
desfazer/refazer, diferença e gravação. A interface só apresenta e encaminha
ações.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from matiz import build, cursors, svgraster
from matiz.errors import Issue, MatizError, ValidationError
from matiz.fsutil import atomic_write
from matiz.i18n import N_, _
from matiz.themes import theme_data
from matiz.tokens import (
    OVERRIDE_FORBIDDEN,
    Choice,
    IntRange,
    Tokens,
    checker_for,
    is_color,
    is_opacity,
    merge_overrides,
    parse_tokens,
    read_toml,
)
from matiz.validators import contrast
from matiz_editor.toml_writer import dumps

GLASS_LEVEL = "modes.glass.level"
HEADER = (
    "# Sobreposição de um tema do Matiz: só os tokens alterados em relação a themes/<tema>/tokens.toml.\n"
    "# Gravado pelo editor; o gerador combina os dois arquivos e valida o resultado completo.\n"
)
# Limite do controle de inteiros sem faixa no esquema (a validação continua valendo).
INT_UI_MAX = 4096
# Graus mostrados ao lado de cada par texto/fundo (WCAG 2.x). O grau é comparado (e "AA" é um código
# da WCAG); a ponte o traduz só para mostrar.
GRADE_AA = 4.5
GRADE_LARGE = 3.0
GRADE_LARGE_TEXT = N_("texto grande")
GRADE_FAIL = N_("falha")


class EditorError(MatizError):
    """Operação recusada pelo editor (somente leitura, valor de tipo errado, etc.)."""


@dataclass(frozen=True)
class Spec:
    """Que controle a interface usa para um token, derivado do esquema de validação."""

    kind: str  # color | choice | int | number | bool | list | text
    options: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None


def spec_for(path: str, default: Any) -> Spec:
    checker = checker_for(path)
    if is_color(checker):
        return Spec("color")
    if isinstance(checker, Choice):
        return Spec("choice", options=checker.options)
    if isinstance(checker, IntRange):
        return Spec("int", minimum=checker.low, maximum=checker.high)
    if is_opacity(checker):
        return Spec("number", minimum=0.0, maximum=1.0)
    if isinstance(default, bool):
        return Spec("bool")
    if isinstance(default, int) and checker is not None:
        # Inteiros sem faixa: 0 é aceito ou o mínimo é 1.
        return Spec("int", minimum=0 if checker(0) is None else 1, maximum=INT_UI_MAX)
    if isinstance(default, list):
        return Spec("list")
    return Spec("text")


@dataclass(frozen=True)
class Field:
    """Um token editável: caminho com pontos, valor padrão do projeto e valor atual."""

    path: str
    default: Any
    value: Any
    spec: Spec

    @property
    def changed(self) -> bool:
        return bool(self.value != self.default)

    @property
    def section(self) -> str:
        return self.path.split(".", 1)[0]


@dataclass(frozen=True)
class ContrastCheck:
    label: str
    mode: str
    ratio: float
    minimum: float
    passed: bool
    foreground: str  # #RRGGBB
    background: str  # o pior fundo efetivo (superfície translúcida sobre preto ou branco)

    @property
    def grade(self) -> str:
        if self.ratio + 1e-9 >= GRADE_AA:
            return "AA"
        if self.ratio + 1e-9 >= GRADE_LARGE:
            return GRADE_LARGE_TEXT
        return GRADE_FAIL


@dataclass(frozen=True)
class Report:
    """Estado da edição atual. Sem `tokens`, a estrutura é inválida e não há contraste."""

    issues: tuple[Issue, ...]
    tokens: Tokens | None
    checks: tuple[ContrastCheck, ...]
    glass_max: float | None

    @property
    def valid(self) -> bool:
        return self.tokens is not None and not self.issues


@dataclass(frozen=True)
class Change:
    path: str
    saved: Any
    edited: Any


@dataclass(frozen=True)
class _Edit:
    path: str
    before: Any  # valor na sobreposição antes da edição; None = padrão
    after: Any


def _flatten(data: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, Mapping):
            flat.update(_flatten(value, path))
        else:
            flat[path] = value
    return flat


def _nest(flat: Mapping[str, Any]) -> dict[str, Any]:
    nested: dict[str, Any] = {}
    for path, value in flat.items():
        *parents, leaf = path.split(".")
        node = nested
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return nested


def _same_type(default: Any, value: Any) -> bool:
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    if isinstance(default, float):
        return isinstance(value, (int, float))
    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    return type(default) is type(value)


class Session:
    """Edição dos tokens de um tema de `themes_dir` (ADR 0018). `overrides` é o arquivo de sobreposição."""

    def __init__(self, themes_dir: Path, theme: str, overrides: Path) -> None:
        self.themes_dir = themes_dir
        self.theme = theme
        self.overrides_path = overrides
        self._defaults = theme_data(themes_dir, theme)
        # Padrões inválidos são erro do projeto, não do usuário.
        self.theme_name = parse_tokens(self._defaults).name
        self._default_values = {
            path: value
            for path, value in _flatten(self._defaults).items()
            if path.split(".", 1)[0] not in OVERRIDE_FORBIDDEN
        }
        self._specs = {path: spec_for(path, value) for path, value in self._default_values.items()}
        self.read_only_reason: str | None = None
        self._saved: dict[str, Any] = {}
        if overrides.exists():
            try:
                data = read_toml(overrides)
                parse_tokens(merge_overrides(self._defaults, data))
            except ValidationError as exc:
                # Nunca "consertar" em silêncio: abre só para leitura e explica.
                self.read_only_reason = f"{overrides}: {exc}"
            else:
                self._saved = _flatten(data)
        self._overrides: dict[str, Any] = dict(self._saved)
        # Cada passo do desfazer é um grupo de edições (uma, ou várias de `set_many`).
        self._undo: list[tuple[_Edit, ...]] = []
        self._redo: list[tuple[_Edit, ...]] = []

    # --- Leitura ------------------------------------------------------------------

    @property
    def read_only(self) -> bool:
        return self.read_only_reason is not None

    def fields(self) -> list[Field]:
        return [
            Field(path, default, self.value(path), self._specs[path]) for path, default in self._default_values.items()
        ]

    def default(self, path: str) -> Any:
        if path not in self._default_values:
            raise EditorError(_("token desconhecido ou não editável: {path!r}").format(path=path))
        return self._default_values[path]

    def value(self, path: str) -> Any:
        return self._overrides.get(path, self.default(path))

    def overrides_flat(self) -> dict[str, Any]:
        """A sobreposição atual, um token por caminho ("color.accent.base")."""
        return dict(self._overrides)

    def overrides(self) -> dict[str, Any]:
        """A sobreposição atual, aninhada como no arquivo."""
        return _nest(self._overrides)

    def changes(self) -> list[Change]:
        """Diferença entre o que está gravado e o que foi editado, para confirmar antes de salvar."""
        paths = sorted(set(self._saved) | set(self._overrides))
        return [
            Change(path, self._saved.get(path, self.default(path)), self.value(path))
            for path in paths
            if self._saved.get(path, self.default(path)) != self.value(path)
        ]

    @property
    def dirty(self) -> bool:
        return self._overrides != self._saved

    # --- Edição -------------------------------------------------------------------

    def _edit(self, path: str, value: Any) -> _Edit | None:
        """A edição que levaria `path` a `value`, conferido o tipo; None se nada muda."""
        default = self.default(path)
        if not _same_type(default, value):
            message = _("{path}: esperado {expected}, recebido {received}")
            raise EditorError(message.format(path=path, expected=type(default).__name__, received=type(value).__name__))
        before = self._overrides.get(path)
        after = None if value == default else value
        return None if before == after else _Edit(path, before, after)

    def set(self, path: str, value: Any, *, merge: bool = False) -> None:
        """Muda um token. `merge` junta com a edição anterior do mesmo token (arrastar um controle)."""
        self._check_writable()
        edit = self._edit(path, value)
        if edit is None:
            return
        self._put(path, edit.after)
        last = self._undo[-1] if self._undo else None
        if merge and last is not None and len(last) == 1 and last[0].path == path and not self._redo:
            self._undo[-1] = (_Edit(path, last[0].before, edit.after),)
        else:
            self._undo.append((edit,))
        self._redo.clear()

    def set_many(self, values: Mapping[str, Any]) -> None:
        """Muda vários tokens numa edição só (um desfazer volta todos). Um tipo errado não muda nenhum."""
        self._check_writable()
        edits = [edit for path, value in values.items() if (edit := self._edit(path, value)) is not None]
        if not edits:
            return
        for edit in edits:
            self._put(edit.path, edit.after)
        self._undo.append(tuple(edits))
        self._redo.clear()

    def reset(self, path: str | None = None) -> None:
        """Volta um token, ou todos, ao padrão do projeto. Cada token volta numa edição própria."""
        paths = [path] if path is not None else sorted(self._overrides)
        for item in paths:
            self.set(item, self.default(item))

    def undo(self) -> bool:
        if not self._undo:
            return False
        group = self._undo.pop()
        for edit in reversed(group):
            self._put(edit.path, edit.before)
        self._redo.append(group)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        group = self._redo.pop()
        for edit in group:
            self._put(edit.path, edit.after)
        self._undo.append(group)
        return True

    def drop_last(self) -> bool:
        """Desfaz a última edição sem deixá-la para refazer: uma tentativa recusada (ADR 0020)."""
        if not self._undo:
            return False
        for edit in reversed(self._undo.pop()):
            self._put(edit.path, edit.before)
        return True

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def _put(self, path: str, value: Any) -> None:
        if value is None:
            self._overrides.pop(path, None)
        else:
            self._overrides[path] = value

    def _check_writable(self) -> None:
        if self.read_only_reason is not None:
            raise EditorError(_("somente leitura: {reason}").format(reason=self.read_only_reason))

    # --- Validação ----------------------------------------------------------------

    def report(self, extra: Mapping[str, Any] | None = None) -> Report:
        """A validação da edição atual; com `extra`, a de como ela ficaria com esses tokens (sem mudar nada)."""
        overrides = self.overrides() if not extra else _nest({**self._overrides, **extra})
        try:
            tokens = parse_tokens(merge_overrides(self._defaults, overrides))
        except ValidationError as exc:
            return Report(issues=exc.issues, tokens=None, checks=(), glass_max=None)
        checks = tuple(
            ContrastCheck(
                r.rule.label,
                r.mode,
                r.ratio,
                r.rule.minimum,
                r.passed,
                tokens.colors[r.rule.fg].hex,
                r.worst_background.hex,
            )
            for mode in sorted(tokens.modes)
            for r in contrast.evaluate(tokens, mode)
        )
        return Report(
            issues=tuple(contrast.check(tokens)),
            tokens=tokens,
            checks=checks,
            glass_max=contrast.max_safe_glass_level(tokens),
        )

    def glass_range(self, report: Report | None = None) -> tuple[float, float] | None:
        """Faixa que o controle do Glass pode oferecer: de level_min ao menor entre level_max e o
        máximo legível. None se a edição atual é inválida ou nenhum nível é legível."""
        report = report or self.report()
        if report.tokens is None or report.glass_max is None:
            return None
        glass = report.tokens.modes["glass"]
        assert glass.level_min is not None and glass.level_max is not None
        return glass.level_min, min(glass.level_max, report.glass_max)

    # --- Gravação -----------------------------------------------------------------

    def save(self) -> Path | None:
        """Grava a sobreposição de forma atômica, só se o conjunto todo for válido.

        A versão anterior fica em `<arquivo>.bak`. Devolve o caminho da cópia, se houve.
        """
        self._check_writable()
        report = self.report()
        if not report.valid:
            raise ValidationError(report.issues)
        backup: Path | None = None
        if self.overrides_path.exists():
            backup = self.overrides_path.with_name(self.overrides_path.name + ".bak")
            atomic_write(backup, self.overrides_path.read_bytes(), mode=0o600)
        atomic_write(self.overrides_path, (HEADER + "\n" + dumps(self.overrides())).encode("utf-8"), mode=0o600)
        self._saved = dict(self._overrides)
        return backup

    def build_tokens(self) -> Tokens:
        """Os tokens da edição atual, validados: o ponto de partida de um build."""
        report = self.report()
        if not report.valid:
            raise ValidationError(report.issues)
        assert report.tokens is not None
        return report.tokens

    def build(self, src_dir: Path, out: Path, repo_root: Path) -> list[build.Difference]:
        """Gera os artefatos da edição atual em `out` (normalmente build/), como `matiz build`."""
        return write_build(self.theme, self.build_tokens(), src_dir, out, repo_root)


def write_build(theme: str, tokens: Tokens, src_dir: Path, out: Path, repo_root: Path) -> list[build.Difference]:
    """Planeja e grava o build do tema, em `out/<tema>/`. Leva segundos (cursores e papel de parede): o
    editor a roda fora da thread da interface, com tokens próprios, que não mudam se a edição continuar."""
    themes = {theme: tokens}
    result = build.plan_themes(themes, src_dir, xcursor=cursors.render_xcursors, raster=svgraster.render_pngs)
    return build.write(result, out, repo_root)
