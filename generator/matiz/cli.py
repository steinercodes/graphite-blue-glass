"""Linha de comando: `python -m matiz {validate,build,contrast}`, para todos os temas ou os de `--theme`.

Códigos de saída: 0 sucesso; 1 validação falhou, saída desatualizada ou
operação recusada; 2 uso incorreto (argparse).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from matiz import build, cursors, svgraster, themes
from matiz.errors import MatizError, ValidationError
from matiz.tokens import MODES, Tokens, read_toml
from matiz.validators import contrast

REPO_ROOT = Path(__file__).resolve().parents[2]


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--theme",
        action="append",
        dest="themes",
        metavar="TEMA",
        help="tema de themes/ (repetível; padrão: todos)",
    )
    parser.add_argument(
        "--themes-dir", type=Path, default=REPO_ROOT / "themes", help="pasta dos temas (padrão: themes/)"
    )
    parser.add_argument("--overrides", type=Path, help="sobreposição do usuário; exige um único --theme")
    parser.add_argument("--src", type=Path, default=REPO_ROOT / "src", help="diretório de templates (padrão: src/)")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="matiz", description="Gerador de temas do Matiz.")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="valida tokens, contraste e templates sem escrever nada")
    _common(validate)

    build_cmd = commands.add_parser("build", help="gera os artefatos Glass e Solid dos temas")
    _common(build_cmd)
    build_cmd.add_argument(
        "--out", type=Path, default=REPO_ROOT / "build", help="destino (padrão: build/); fica só com os temas pedidos"
    )
    build_cmd.add_argument("--check", action="store_true", help="só compara com o destino; não escreve")
    build_cmd.add_argument("--force", action="store_true", help="sobrescreve arquivos gerados editados à mão")

    report = commands.add_parser("contrast", help="mostra a tabela de contraste por modo")
    _common(report)
    report.add_argument("--mode", choices=MODES, help="limita a um modo")
    report.add_argument("--glass-level", type=float, help="avalia o Glass em outro nível, sem alterar arquivos")
    return parser


def _load(args: argparse.Namespace) -> dict[str, Tokens]:
    if args.overrides is None:
        return themes.load_themes(args.themes_dir, args.themes)
    if not args.themes or len(args.themes) != 1:
        raise MatizError("--overrides vale para um tema só: indique-o com --theme")
    slug = args.themes[0]
    return {slug: themes.load_theme(args.themes_dir, slug, read_toml(args.overrides))}


def _cmd_validate(args: argparse.Namespace, out: TextIO) -> int:
    for slug, tokens in _load(args).items():
        result = build.plan(tokens, args.src)
        print(
            f"OK: {tokens.name} ({slug}): {len(tokens.colors)} cores, {len(tokens.contrast)} regras de contraste x "
            f"{len(tokens.modes)} modos, {len(result.files)} arquivos renderizados e validados.",
            file=out,
        )
        print(_glass_summary(tokens), file=out)
    return 0


def _glass_summary(tokens: Tokens) -> str:
    glass = tokens.modes["glass"]
    safe = contrast.max_safe_glass_level(tokens)
    safe_text = "nenhum" if safe is None else f"{safe:g}"
    faixa = f"{glass.level_min:g} a {glass.level_max:g}"
    return f"Nível Glass: {glass.level:g} (faixa {faixa}; máximo legível: {safe_text})"


def _cmd_build(args: argparse.Namespace, out: TextIO) -> int:
    result = build.plan_themes(_load(args), args.src, xcursor=cursors.render_xcursors, raster=svgraster.render_pngs)
    if args.check:
        target = args.out.expanduser().resolve()
        differences = build.diff(result, target)
        for difference in differences:
            print(difference, file=out)
        if differences:
            print(f"Desatualizado: {len(differences)} diferença(s) em {target}.", file=out)
            return 1
        print(f"Atualizado: {target}", file=out)
        return 0
    changes = build.write(result, args.out, REPO_ROOT, force=args.force)
    for change in changes:
        print(change, file=out)
    print(f"{len(changes)} alteração(ões) em {args.out.expanduser().resolve()}.", file=out)
    return 0


def _cmd_contrast(args: argparse.Namespace, out: TextIO) -> int:
    failed = False
    for slug, tokens in _load(args).items():
        print(f"# {tokens.name} ({slug})", file=out)
        failed |= _contrast_report(tokens, args, out)
    return 1 if failed else 0


def _contrast_report(tokens: Tokens, args: argparse.Namespace, out: TextIO) -> bool:
    if args.glass_level is not None:
        try:
            tokens = tokens.with_glass_level(args.glass_level)
        except ValueError as exc:
            raise MatizError(str(exc)) from None
    print(_glass_summary(tokens), file=out)
    failed = False
    for mode in [args.mode] if args.mode else sorted(tokens.modes):
        print(f"\n== {tokens.modes[mode].title} ==", file=out)
        for result in contrast.evaluate(tokens, mode):
            status = "ok   " if result.passed else "FALHA"
            failed |= not result.passed
            surface = f"  [{result.rule.surface} {result.opacity:.2f}]" if result.opacity < 1 else ""
            print(
                f"{status} {result.ratio:5.2f}:1 (mín {result.rule.minimum:g})  {result.rule.label}{surface}",
                file=out,
            )
    print(file=out)
    return failed


def main(argv: Sequence[str] | None = None, out: TextIO = sys.stdout, err: TextIO = sys.stderr) -> int:
    args = _parser().parse_args(argv)
    handlers = {"validate": _cmd_validate, "build": _cmd_build, "contrast": _cmd_contrast}
    try:
        return handlers[args.command](args, out)
    except ValidationError as exc:
        print(f"Erro de validação — {exc}", file=err)
        return 1
    except MatizError as exc:
        print(f"Erro: {exc}", file=err)
        return 1
