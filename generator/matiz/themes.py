"""Temas do Matiz (ADR 0018): um por pasta em `themes/<nome>/tokens.toml`.

Um tema completo traz todos os tokens. Um tema derivado declara `extends = "<outro>"` em
`[meta]` e traz só o que muda, com as mesmas regras da sobreposição do usuário: troca valores
existentes e acrescenta cores à paleta. As regras de contraste vêm do tema de base.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from matiz.errors import Issue, ValidationError
from matiz.i18n import _
from matiz.tokens import Tokens, merge_overrides, parse_tokens, read_toml

TOKENS_FILE = "tokens.toml"
# O primeiro tema, e o escolhido quando nenhum é pedido.
DEFAULT_THEME = "obsidiana"
# Nome da pasta: vira caminho no build e argumento de linha de comando.
SLUG = re.compile(r"[a-z][a-z0-9-]{0,39}")
# Campos de [meta] de um tema derivado; `schema`, `name` e `id` substituem os da base.
DERIVED_META = ("schema", "name", "id", "extends")


@dataclass(frozen=True)
class ThemeInfo:
    slug: str
    name: str
    id: str


def check_slug(slug: str) -> str:
    if SLUG.fullmatch(slug) is None:
        raise ValidationError([Issue(slug, _("nome de tema inválido: use letras minúsculas, dígitos e hífen"))])
    return slug


def available(themes_dir: Path) -> list[str]:
    """Os temas em `themes_dir`, em ordem alfabética: as pastas com um tokens.toml."""
    if not themes_dir.is_dir():
        return []
    return sorted(
        entry.name
        for entry in themes_dir.iterdir()
        if entry.is_dir() and SLUG.fullmatch(entry.name) and (entry / TOKENS_FILE).is_file()
    )


def theme_data(themes_dir: Path, slug: str) -> dict[str, Any]:
    """Os tokens do tema, com a herança resolvida, ainda sem validar."""
    return _resolve(themes_dir, check_slug(slug), ())


def _resolve(themes_dir: Path, slug: str, chain: tuple[str, ...]) -> dict[str, Any]:
    path = themes_dir / slug / TOKENS_FILE
    if not path.is_file():
        raise ValidationError([Issue(str(path), _("tema {slug!r} não encontrado").format(slug=slug))])
    data = read_toml(path)
    meta = data.get("meta")
    base_slug = meta.get("extends") if isinstance(meta, dict) else None
    if base_slug is None:
        return data
    where = f"{path}: meta.extends"
    if not isinstance(base_slug, str) or SLUG.fullmatch(base_slug) is None:
        raise ValidationError([Issue(where, _("deve ser o nome da pasta de outro tema"))])
    if base_slug in (*chain, slug):
        raise ValidationError(
            [Issue(where, _("herança circular: {chain}").format(chain=" -> ".join((*chain, slug, base_slug))))]
        )
    assert isinstance(meta, dict)
    unknown = sorted(set(meta) - set(DERIVED_META))
    if unknown:
        raise ValidationError(
            [Issue(f"{path}: meta", _("chave(s) desconhecida(s): {keys}").format(keys=", ".join(unknown)))]
        )
    base = _resolve(themes_dir, base_slug, (*chain, slug))
    merged = merge_overrides(base, {key: value for key, value in data.items() if key != "meta"})
    merged["meta"] = {**base["meta"], **{key: value for key, value in meta.items() if key != "extends"}}
    return merged


def load_theme(themes_dir: Path, slug: str, overrides: Mapping[str, Any] | None = None) -> Tokens:
    """Carrega e valida um tema, com a sobreposição do usuário por cima, se houver."""
    data = theme_data(themes_dir, slug)
    if overrides:
        data = merge_overrides(data, overrides)
    return parse_tokens(data)


def load_themes(themes_dir: Path, slugs: list[str] | None = None) -> dict[str, Tokens]:
    """Vários temas de uma vez; ids repetidos são recusados, porque viram os mesmos nomes no Plasma."""
    chosen = available(themes_dir) if slugs is None else slugs
    if not chosen:
        raise ValidationError([Issue(str(themes_dir), _("nenhum tema encontrado"))])
    themes = {slug: load_theme(themes_dir, slug) for slug in chosen}
    check_unique_ids(themes)
    return themes


def check_unique_ids(themes: Mapping[str, Tokens]) -> None:
    seen: dict[str, str] = {}
    issues = []
    for slug, tokens in themes.items():
        if tokens.id in seen:
            issues.append(
                Issue(
                    f"themes/{slug}",
                    _("meta.id {id!r} repete o do tema {other!r}").format(id=tokens.id, other=seen[tokens.id]),
                )
            )
        seen.setdefault(tokens.id, slug)
    if issues:
        raise ValidationError(issues)


def info(slug: str, tokens: Tokens) -> ThemeInfo:
    return ThemeInfo(slug, tokens.name, tokens.id)
