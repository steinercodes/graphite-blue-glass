"""Linha de comando: `python -m matiz {validate,build,contrast,i18n}`, para todos os temas ou os de `--theme`.

Códigos de saída: 0 sucesso; 1 validação falhou, saída desatualizada ou
operação recusada; 2 uso incorreto (argparse).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from matiz import build, cursors, i18n, svgraster, themes
from matiz.errors import MatizError, ValidationError
from matiz.i18n import _
from matiz.tokens import MODES, Tokens, read_toml
from matiz.validators import contrast

REPO_ROOT = Path(__file__).resolve().parents[2]


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--theme",
        action="append",
        dest="themes",
        metavar=_("TEMA"),
        help=_("tema de themes/ (repetível; padrão: todos)"),
    )
    parser.add_argument(
        "--themes-dir", type=Path, default=REPO_ROOT / "themes", help=_("pasta dos temas (padrão: themes/)")
    )
    parser.add_argument("--overrides", type=Path, help=_("sobreposição do usuário; exige um único --theme"))
    parser.add_argument("--src", type=Path, default=REPO_ROOT / "src", help=_("diretório de templates (padrão: src/)"))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="matiz", description=_("Gerador de temas do Matiz."))
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help=_("valida tokens, contraste e templates sem escrever nada"))
    _common(validate)

    build_cmd = commands.add_parser("build", help=_("gera os artefatos Glass e Solid dos temas"))
    _common(build_cmd)
    build_cmd.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "build",
        help=_("destino (padrão: build/); fica só com os temas pedidos"),
    )
    build_cmd.add_argument("--check", action="store_true", help=_("só compara com o destino; não escreve"))
    build_cmd.add_argument("--force", action="store_true", help=_("sobrescreve arquivos gerados editados à mão"))

    report = commands.add_parser("contrast", help=_("mostra a tabela de contraste por modo"))
    _common(report)
    report.add_argument("--mode", choices=MODES, help=_("limita a um modo"))
    report.add_argument("--glass-level", type=float, help=_("avalia o Glass em outro nível, sem alterar arquivos"))

    translations = commands.add_parser("i18n", help=_("confere e atualiza os catálogos de tradução (i18n/)"))
    actions = translations.add_subparsers(dest="action", required=True)
    actions.add_parser("check", help=_("confere se todo texto marcado tem tradução em todos os idiomas"))
    actions.add_parser("update", help=_("regrava os catálogos com os textos do código (novos entram vazios)"))
    todo = actions.add_parser("todo", help=_("lista, em JSON, os textos sem tradução de um idioma"))
    todo.add_argument("--lang", required=True, choices=i18n.TRANSLATED, help=_("idioma"))
    todo.add_argument("--limit", type=int, default=0, help=_("no máximo tantos textos (padrão: todos)"))
    fill = actions.add_parser(
        "fill", help=_("grava as traduções de um arquivo JSON (objeto do texto em português para a tradução)")
    )
    fill.add_argument("--lang", required=True, choices=i18n.TRANSLATED, help=_("idioma"))
    fill.add_argument("file", type=Path, help=_("arquivo JSON"))
    return parser


def _load(args: argparse.Namespace) -> dict[str, Tokens]:
    if args.overrides is None:
        return themes.load_themes(args.themes_dir, args.themes)
    if not args.themes or len(args.themes) != 1:
        raise MatizError(_("--overrides vale para um tema só: indique-o com --theme"))
    slug = args.themes[0]
    return {slug: themes.load_theme(args.themes_dir, slug, read_toml(args.overrides))}


def _cmd_validate(args: argparse.Namespace, out: TextIO) -> int:
    for slug, tokens in _load(args).items():
        result = build.plan(tokens, args.src)
        print(
            _(
                "OK: {theme} ({slug}): {colors} cores, {rules} regras de contraste x {modes} modos, "
                "{files} arquivos renderizados e validados."
            ).format(
                theme=tokens.name,
                slug=slug,
                colors=len(tokens.colors),
                rules=len(tokens.contrast),
                modes=len(tokens.modes),
                files=len(result.files),
            ),
            file=out,
        )
        print(_glass_summary(tokens), file=out)
    return 0


def _glass_summary(tokens: Tokens) -> str:
    glass = tokens.modes["glass"]
    safe = contrast.max_safe_glass_level(tokens)
    safe_text = _("nenhum") if safe is None else f"{safe:g}"
    return _("Nível Glass: {level} (faixa {low} a {high}; máximo legível: {safe})").format(
        level=f"{glass.level:g}", low=f"{glass.level_min:g}", high=f"{glass.level_max:g}", safe=safe_text
    )


def _cmd_build(args: argparse.Namespace, out: TextIO) -> int:
    result = build.plan_themes(_load(args), args.src, xcursor=cursors.render_xcursors, raster=svgraster.render_pngs)
    if args.check:
        target = args.out.expanduser().resolve()
        differences = build.diff(result, target)
        for difference in differences:
            print(difference, file=out)
        if differences:
            print(
                _("Desatualizado: {count} diferença(s) em {target}.").format(count=len(differences), target=target),
                file=out,
            )
            return 1
        print(_("Atualizado: {target}").format(target=target), file=out)
        return 0
    changes = build.write(result, args.out, REPO_ROOT, force=args.force)
    for change in changes:
        print(change, file=out)
    print(
        _("{count} alteração(ões) em {target}.").format(count=len(changes), target=args.out.expanduser().resolve()),
        file=out,
    )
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
            # Coluna de largura fixa: o rótulo traduzido é completado com espaços até a largura de "FALHA".
            status = _("ok") if result.passed else _("FALHA")
            failed |= not result.passed
            surface = f"  [{result.rule.surface} {result.opacity:.2f}]" if result.opacity < 1 else ""
            line = _("{status} {ratio}:1 (mín {minimum})  {label}").format(
                status=status.ljust(5),
                ratio=f"{result.ratio:5.2f}",
                minimum=f"{result.rule.minimum:g}",
                label=_(result.rule.label),
            )
            print(line + surface, file=out)
    print(file=out)
    return failed


def _cmd_i18n(args: argparse.Namespace, out: TextIO) -> int:
    if args.action == "check":
        issues = i18n.check()
        for issue in issues:
            print(issue, file=out)
        if issues:
            print(_("Traduções incompletas: {count} problema(s).").format(count=len(issues)), file=out)
            return 1
        count = len(i18n.extract())
        print(
            _("OK: {count} textos traduzidos em {languages}.").format(
                count=count, languages=", ".join(i18n.TRANSLATED)
            ),
            file=out,
        )
        return 0
    if args.action == "update":
        for code, missing in i18n.update().items():
            print(_("{lang}: {count} texto(s) sem tradução").format(lang=code, count=missing), file=out)
        return 0
    if args.action == "todo":
        entries = i18n.read_po(i18n.CATALOG_DIR / f"{args.lang}.po")
        used = i18n.extract()
        pending = {msgid: used[msgid][0] for msgid in sorted(used) if not entries.get(msgid)}
        if args.limit > 0:
            pending = dict(list(pending.items())[: args.limit])
        print(json.dumps(pending, ensure_ascii=False, indent=1), file=out)
        return 0
    try:
        data = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MatizError(_("não foi possível ler {file}: {error}").format(file=args.file, error=exc)) from None
    if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in data.items()):
        raise MatizError(_("{file} deve ser um objeto JSON de textos").format(file=args.file))
    print(
        _("{count} tradução(ões) gravada(s) em i18n/{lang}.po").format(
            count=i18n.fill(args.lang, data), lang=args.lang
        ),
        file=out,
    )
    return 0


def main(argv: Sequence[str] | None = None, out: TextIO = sys.stdout, err: TextIO = sys.stderr) -> int:
    args = _parser().parse_args(argv)
    handlers = {"validate": _cmd_validate, "build": _cmd_build, "contrast": _cmd_contrast, "i18n": _cmd_i18n}
    try:
        return handlers[args.command](args, out)
    except ValidationError as exc:
        print(_("Erro de validação — {error}").format(error=exc), file=err)
        return 1
    except MatizError as exc:
        print(_("Erro: {error}").format(error=exc), file=err)
        return 1
