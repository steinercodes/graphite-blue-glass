"""Linha de comando: `python -m gbg {validate,build,contrast}`.

Códigos de saída: 0 sucesso; 1 validação falhou, saída desatualizada ou
operação recusada; 2 uso incorreto (argparse).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from gbg import build
from gbg.errors import GbgError, ValidationError
from gbg.tokens import MODES, Tokens, load_tokens
from gbg.validators import contrast

REPO_ROOT = Path(__file__).resolve().parents[2]


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--tokens",
        type=Path,
        default=REPO_ROOT / "palette" / "tokens.toml",
        help="arquivo de tokens (padrão: palette/tokens.toml)",
    )
    parser.add_argument("--overrides", type=Path, help="sobreposição do usuário aplicada sobre os tokens")
    parser.add_argument("--src", type=Path, default=REPO_ROOT / "src", help="diretório de templates (padrão: src/)")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gbg", description="Gerador do Graphite Blue Glass.")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="valida tokens, contraste e templates sem escrever nada")
    _common(validate)

    build_cmd = commands.add_parser("build", help="gera os artefatos Glass e Solid")
    _common(build_cmd)
    build_cmd.add_argument("--out", type=Path, default=REPO_ROOT / "build", help="destino (padrão: build/)")
    build_cmd.add_argument("--check", action="store_true", help="só compara com o destino; não escreve")
    build_cmd.add_argument("--force", action="store_true", help="sobrescreve arquivos gerados editados à mão")

    report = commands.add_parser("contrast", help="mostra a tabela de contraste por modo")
    _common(report)
    report.add_argument("--mode", choices=MODES, help="limita a um modo")
    return parser


def _load(args: argparse.Namespace) -> Tokens:
    return load_tokens(args.tokens, args.overrides)


def _cmd_validate(args: argparse.Namespace, out: TextIO) -> int:
    tokens = _load(args)
    result = build.plan(tokens, args.src)
    print(
        f"OK: {len(tokens.colors)} cores, {len(tokens.contrast)} regras de contraste x {len(tokens.modes)} modos, "
        f"{len(result.files)} arquivos renderizados e validados.",
        file=out,
    )
    return 0


def _cmd_build(args: argparse.Namespace, out: TextIO) -> int:
    tokens = _load(args)
    result = build.plan(tokens, args.src)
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
    tokens = _load(args)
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
    return 1 if failed else 0


def main(argv: Sequence[str] | None = None, out: TextIO = sys.stdout, err: TextIO = sys.stderr) -> int:
    args = _parser().parse_args(argv)
    handlers = {"validate": _cmd_validate, "build": _cmd_build, "contrast": _cmd_contrast}
    try:
        return handlers[args.command](args, out)
    except ValidationError as exc:
        print(f"Erro de validação — {exc}", file=err)
        return 1
    except GbgError as exc:
        print(f"Erro: {exc}", file=err)
        return 1
