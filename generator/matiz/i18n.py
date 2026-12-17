"""Tradução dos textos do Matiz conforme o idioma do sistema (ADR 0019).

O texto em português fica no código e é a chave; `i18n/<idioma>.po` (formato do gettext, sem
contexto nem plural) traz as traduções. Idiomas: português, inglês, espanhol, italiano e alemão.
Um idioma do sistema que não seja nenhum deles recebe o inglês.

Marcadores, por linguagem (o que `extract` reconhece):
- Python: `_("texto {nome}")`, com `.format(nome=...)` depois; f-strings não podem ser traduzidas.
  Um texto guardado numa constante do módulo é marcado com `N_("...")` (não traduz) e traduzido
  onde é exibido, com `_(constante)`: a tradução acontece na hora de mostrar, não na importação.
- QML e JavaScript: `S.t("texto %1")` (biblioteca `Strings.js` gerada para os plasmoids, a tela de
  login e a tela de abertura) ou `i18n.t("texto %1")` (objeto do Vitral e do editor), com
  `.arg(...)` depois.
- C++: `T("texto %1")`, com `.arg(...)` depois.
- Metadados (`metadata.json` e `.desktop` de src/): os valores de Name, Description, Comment e
  GenericName; os marcadores `{{ ... }}` do template viram `%1`, `%2`... na chave.

O mesmo texto vale em todos os componentes; os marcadores (`{nome}`, `%1`) precisam aparecer iguais
na tradução.
"""

from __future__ import annotations

import ast
import json
import os
import re
import sys
import tomllib
from collections.abc import Callable, Iterable, Mapping
from functools import cache
from pathlib import Path

from matiz.errors import Issue, ValidationError

SOURCE = "pt"
FALLBACK = "en"
LANGUAGES = (SOURCE, "en", "es", "it", "de")
TRANSLATED = tuple(language for language in LANGUAGES if language != SOURCE)
REPO = Path(__file__).resolve().parents[2]
CATALOG_DIR = REPO / "i18n"
TEMPLATE = "matiz.pot"

# Variáveis do ambiente, na ordem em que o Qt (QLocale::uiLanguages, Qt 6.12) as lê: LANGUAGE (lista)
# vence, também com a localidade C; depois LC_ALL, LC_MESSAGES e LANG. O Plasma exporta LANGUAGE e
# LANG pela escolha em Configurações > Região e idioma. Python, QML e o Vitral escolhem igual.
LANGUAGE_VARIABLES = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")

_PYTHON_PLACEHOLDER = re.compile(r"\{(\w*)(?:![rsa])?(?::[^{}]*)?\}")
_QT_PLACEHOLDER = re.compile(r"%(\d+)")


def choose(candidates: Iterable[str]) -> str:
    """O primeiro idioma suportado da lista do sistema (`pt_BR.UTF-8`, `es-ES`, `de`...); senão, inglês."""
    for candidate in candidates:
        base = re.split(r"[_.@-]", candidate.strip(), maxsplit=1)[0].lower()
        if base in LANGUAGES:
            return base
    return FALLBACK


def system_languages(env: Mapping[str, str]) -> list[str]:
    """A lista de idiomas do ambiente, na ordem de preferência (como o Qt)."""
    found = [part for part in env.get("LANGUAGE", "").split(":") if part]
    locale = next((env[name] for name in LANGUAGE_VARIABLES[1:] if env.get(name)), "")
    if locale:
        found.append(locale)
    return found


def language(env: Mapping[str, str] | None = None) -> str:
    return choose(system_languages(os.environ if env is None else env))


# --- Catálogos .po ----------------------------------------------------------------


def _unquote(text: str, where: str) -> str:
    if not (len(text) >= 2 and text[0] == text[-1] == '"'):
        raise ValidationError([Issue(where, "esperado um texto entre aspas")])
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError([Issue(where, f"texto entre aspas inválido ({exc.msg})")]) from None
    if not isinstance(value, str):
        raise ValidationError([Issue(where, "esperado um texto entre aspas")])
    return value


def parse_po(text: str, name: str) -> dict[str, str]:
    """Lê um catálogo do gettext: só msgid e msgstr. Entradas `fuzzy`, contexto e plural são erro."""
    entries: dict[str, str] = {}
    issues: list[Issue] = []
    fields: dict[str, str] = {}
    current = ""
    fuzzy = False
    start = 0

    def finish() -> None:
        nonlocal fields, fuzzy, current
        if fields:
            where = f"{name}:{start}"
            if set(fields) != {"msgid", "msgstr"}:
                issues.append(Issue(where, "entrada sem msgid ou msgstr"))
            elif fields["msgid"]:
                if fuzzy:
                    issues.append(Issue(where, f"tradução marcada como fuzzy: {fields['msgid']!r}"))
                if fields["msgid"] in entries:
                    issues.append(Issue(where, f"texto repetido: {fields['msgid']!r}"))
                entries[fields["msgid"]] = fields["msgstr"]
        fields, fuzzy, current = {}, False, ""

    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            finish()
            continue
        if line.startswith("#,"):
            fuzzy = fuzzy or "fuzzy" in line
            continue
        if line.startswith("#"):
            continue
        keyword, _sep, rest = line.partition(" ")
        if keyword in {"msgid", "msgstr"}:
            if keyword == "msgid" and fields:
                finish()
            if keyword in fields:
                issues.append(Issue(f"{name}:{number}", f"{keyword} repetido na mesma entrada"))
            if not fields:
                start = number
            current = keyword
            fields[keyword] = _unquote(rest.strip(), f"{name}:{number}")
        elif keyword in {"msgctxt", "msgid_plural"} or keyword.startswith("msgstr["):
            issues.append(Issue(f"{name}:{number}", f"{keyword} não é usado pelo Matiz"))
        elif line.startswith('"') and current:
            fields[current] += _unquote(line, f"{name}:{number}")
        else:
            issues.append(Issue(f"{name}:{number}", f"linha não reconhecida: {line[:40]!r}"))
    finish()
    if issues:
        raise ValidationError(issues)
    return entries


def read_po(path: Path) -> dict[str, str]:
    return parse_po(path.read_text(encoding="utf-8"), path.name)


def _quote(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def po_text(entries: Mapping[str, str], language_code: str, sources: Mapping[str, list[str]]) -> str:
    """Um catálogo completo, em ordem alfabética do texto, com onde cada texto aparece."""
    lines = [
        "# Traduções do Matiz (ADR 0019). O msgid é o texto em português do código.",
        f"# Idioma: {language_code}. Atualize com `make i18n-update`; confira com `make i18n-check`.",
        'msgid ""',
        'msgstr ""',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        f'"Language: {language_code}\\n"',
        "",
    ]
    for msgid in sorted(entries):
        # Só o arquivo, sem a linha: editar um arquivo não muda o catálogo (`todo` mostra a linha).
        files = sorted({re.sub(r":\d+$", "", where) for where in sources.get(msgid, [])})
        lines.extend(f"#: {where}" for where in files[:3])
        lines.append(f"msgid {_quote(msgid)}")
        lines.append(f"msgstr {_quote(entries[msgid])}")
        lines.append("")
    return "\n".join(lines)


# --- Metadados (metadata.json e .desktop) ---------------------------------------------

METADATA_NAMES = ("metadata.json", "metadata.json.in", "metadata.desktop", "metadata.desktop.in")
METADATA_KEYS = ("Name", "Description", "Comment", "GenericName")
_KEYS = "|".join(METADATA_KEYS)
_JSON_ENTRY = re.compile(r'^(?P<indent>\s*)"(?P<key>' + _KEYS + r')":\s*"(?P<value>.*)"(?P<comma>,?)\s*$')
_DESKTOP_ENTRY = re.compile(r"^(?P<key>" + _KEYS + r")=(?P<value>.*)$")
_TEMPLATE_MARKER = re.compile(r"\{\{[^{}]*\}\}")
_WORD = re.compile(r"[^\W\d_]{3,}")


def metadata_kind(name: str) -> str:
    return "json" if ".json" in name else "desktop"


def _metadata_lines(text: str, kind: str) -> list[tuple[int, re.Match[str]]]:
    """As linhas traduzíveis: os campos de METADATA_KEYS, menos os nomes dos autores (`Authors`)."""
    found: list[tuple[int, re.Match[str]]] = []
    authors = False
    for number, line in enumerate(text.splitlines()):
        if kind == "json":
            if '"Authors"' in line or authors:
                authors = "]" not in line
                continue
            match = _JSON_ENTRY.match(line)
        else:
            match = _DESKTOP_ENTRY.match(line)
        if match:
            found.append((number, match))
    return found


def metadata_msgid(template_value: str) -> str | None:
    """A chave de um valor do template: marcadores viram %1, %2...; sem palavra fora deles, nada a traduzir."""
    counter = iter(range(1, 100))
    msgid = _TEMPLATE_MARKER.sub(lambda _m: f"%{next(counter)}", template_value)
    return msgid if _WORD.search(_QT_PLACEHOLDER.sub("", msgid)) else None


def localize_metadata(
    template: str,
    rendered: str,
    kind: str,
    lookup: Callable[[str, str], str],
    render_marker: Callable[[str], str],
) -> str:
    """Troca cada campo traduzível pelo inglês (o que o KDE mostra sem tradução) e acrescenta, antes
    dele, `Campo[idioma]` para os demais idiomas. `template` e `rendered` têm as mesmas linhas (o
    renderizador não cria nem junta linhas); `render_marker` dá o valor de um marcador `{{ ... }}`;
    `lookup(chave, idioma)` dá a tradução.
    """
    lines = rendered.splitlines(keepends=True)
    others = [code for code in LANGUAGES if code != FALLBACK]
    for number, match in reversed(_metadata_lines(template, kind)):
        msgid = metadata_msgid(match.group("value"))
        if msgid is None:
            continue
        values = [render_marker(marker) for marker in _TEMPLATE_MARKER.findall(match.group("value"))]
        key = match.group("key")
        ending = "\n" if lines[number].endswith("\n") else ""

        def text(code: str, values: list[str] = values, msgid: str = msgid) -> str:
            return _QT_PLACEHOLDER.sub(lambda m: values[int(m.group(1)) - 1], lookup(msgid, code))

        if kind == "json":
            indent = match.group("indent")
            new = [f'{indent}"{key}[{code}]": {_quote(text(code))},\n' for code in others]
            new.append(f'{indent}"{key}": {_quote(text(FALLBACK))}{match.group("comma")}{ending}')
        else:
            new = [f"{key}[{code}]={text(code)}\n" for code in others]
            new.append(f"{key}={text(FALLBACK)}{ending}")
        lines[number : number + 1] = new
    return "".join(lines)


# --- Extração dos textos marcados ---------------------------------------------------

# Pastas do repositório com textos para o usuário, e a linguagem de cada uma.
SCAN = {
    "python": ("generator/matiz", "scripts/matiz_install", "editor/matiz_editor", "editor/matiz_settings"),
    "qml": ("src", "vitral/qml", "editor/matiz_editor/qml", "editor/matiz_settings/qml"),
    "cpp": ("vitral/src",),
    "metadata": ("src",),
}
QML_SUFFIXES = (".qml", ".js", ".qml.in", ".js.in")
CPP_SUFFIXES = (".cpp", ".h")
# Textos de tokens que aparecem na interface: traduzidos quando são o valor de um tema do repositório
# (um texto trocado pelo usuário fica como está). Também os `label` das regras de [[contrast]].
TEXT_TOKENS = (("layout", "topbar", "launcher_label"),)
QML_MARKER = re.compile(r"""\b(?:S|i18n)\.t\(\s*("(?:[^"\\\n]|\\.)*")\s*([,)+])""")
_CPP_MARKER = re.compile(r"""\bT\(\s*("(?:[^"\\\n]|\\.)*")\s*([,)+])""")
PYTHON_MARKERS = ("_", "N_")


def _extract_python(text: str, where: str, found: dict[str, list[str]], issues: list[Issue]) -> None:
    for node in ast.walk(ast.parse(text, filename=where)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in PYTHON_MARKERS:
            place = f"{where}:{node.lineno}"
            if len(node.args) != 1 or node.keywords:
                issues.append(Issue(place, f"{node.func.id}() recebe só o texto"))
                continue
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                found.setdefault(arg.value, []).append(place)
            elif node.func.id == "N_" or not isinstance(arg, (ast.Name, ast.Attribute, ast.Subscript, ast.Call)):
                # _(constante) traduz um texto marcado com N_ em outro lugar; um literal composto, não.
                issues.append(Issue(place, f"{node.func.id}() precisa de um texto literal (f-string não é traduzida)"))


def quoted_markers(text: str, marker: re.Pattern[str], where: str, issues: list[Issue]) -> list[tuple[str, int]]:
    """Os textos marcados de um arquivo QML, JavaScript ou C++, com a linha de cada um."""
    result: list[tuple[str, int]] = []
    for match in marker.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        if match.group(2) == "+":
            issues.append(Issue(f"{where}:{line}", "texto marcado concatenado: use %1 e .arg()"))
            continue
        result.append((json.loads(match.group(1)), line))
    return result


def qml_keys(text: str, where: str) -> list[str]:
    """As chaves de `S.t`/`i18n.t` de um texto QML; erro se houver concatenação."""
    issues: list[Issue] = []
    keys = [key for key, _line in quoted_markers(text, QML_MARKER, where, issues)]
    if issues:
        raise ValidationError(issues)
    return keys


def _extract_metadata(text: str, where: str, kind: str, found: dict[str, list[str]]) -> None:
    for number, match in _metadata_lines(text, kind):
        msgid = metadata_msgid(match.group("value"))
        if msgid is not None:
            found.setdefault(msgid, []).append(f"{where}:{number + 1}")


def _extract_tokens(repo: Path, found: dict[str, list[str]]) -> None:
    for tokens in sorted((repo / "themes").glob("*/tokens.toml")):
        data = tomllib.loads(tokens.read_text(encoding="utf-8"))
        for path in TEXT_TOKENS:
            value: object = data
            for part in path:
                value = value.get(part) if isinstance(value, dict) else None
            if isinstance(value, str):
                found.setdefault(value, []).append(f"{tokens.relative_to(repo)}: {'.'.join(path)}")
        rules = data.get("contrast", [])
        for index, rule in enumerate(rules if isinstance(rules, list) else []):
            if isinstance(rule, dict) and isinstance(rule.get("label"), str):
                found.setdefault(rule["label"], []).append(f"{tokens.relative_to(repo)}: contrast[{index}].label")


def extract(repo: Path = REPO) -> dict[str, list[str]]:
    """Todos os textos marcados do repositório, com onde aparecem."""
    found: dict[str, list[str]] = {}
    issues: list[Issue] = []
    for kind, folders in SCAN.items():
        for folder in folders:
            for path in sorted((repo / folder).rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts:
                    continue
                where = str(path.relative_to(repo))
                if kind == "python" and path.suffix == ".py":
                    _extract_python(path.read_text(encoding="utf-8"), where, found, issues)
                elif kind == "qml" and path.name.endswith(QML_SUFFIXES):
                    for key, line in quoted_markers(path.read_text(encoding="utf-8"), QML_MARKER, where, issues):
                        found.setdefault(key, []).append(f"{where}:{line}")
                elif kind == "cpp" and path.suffix in CPP_SUFFIXES:
                    for key, line in quoted_markers(path.read_text(encoding="utf-8"), _CPP_MARKER, where, issues):
                        found.setdefault(key, []).append(f"{where}:{line}")
                elif kind == "metadata" and path.name in METADATA_NAMES:
                    _extract_metadata(path.read_text(encoding="utf-8"), where, metadata_kind(path.name), found)
    _extract_tokens(repo, found)
    if issues:
        raise ValidationError(issues)
    return found


def placeholders(text: str) -> tuple[list[str], list[str], int]:
    """Os marcadores de um texto: os do Python (`{nome}`), os do Qt (`%1`) e as chaves soltas."""
    unescaped = text.replace("{{", "").replace("}}", "")  # chaves duplicadas são literais no format()
    stray = _PYTHON_PLACEHOLDER.sub("", unescaped)
    return (
        sorted(_PYTHON_PLACEHOLDER.findall(unescaped)),
        sorted(_QT_PLACEHOLDER.findall(text)),
        stray.count("{") + stray.count("}"),
    )


def check(repo: Path = REPO, catalog_dir: Path = CATALOG_DIR) -> list[Issue]:
    """Cada texto marcado tem tradução não vazia em cada idioma, com os mesmos marcadores; nada sobra."""
    used = extract(repo)
    issues: list[Issue] = []
    for code in TRANSLATED:
        path = catalog_dir / f"{code}.po"
        if not path.is_file():
            issues.append(Issue(str(path), "catálogo ausente; rode `make i18n-update`"))
            continue
        try:
            entries = read_po(path)
        except ValidationError as exc:
            issues.extend(exc.issues)
            continue
        for msgid in sorted(used):
            translation = entries.get(msgid, "")
            where = f"{path.name}: {used[msgid][0]}"
            if not translation:
                issues.append(Issue(where, f"sem tradução: {msgid!r}"))
            elif placeholders(translation) != placeholders(msgid):
                issues.append(Issue(where, f"marcadores diferentes em {translation!r} (original: {msgid!r})"))
            elif translation.endswith("\n") != msgid.endswith("\n"):
                issues.append(Issue(where, f"quebra de linha no fim diferente em {translation!r}"))
        issues.extend(
            Issue(path.name, f"texto que não aparece mais no código: {msgid!r}")
            for msgid in sorted(set(entries) - set(used))
        )
    return issues


def update(repo: Path = REPO, catalog_dir: Path = CATALOG_DIR) -> dict[str, int]:
    """Regrava o modelo e os catálogos com os textos atuais: os novos entram vazios, os que saíram saem.

    Devolve quantos textos ficaram sem tradução em cada idioma.
    """
    used = extract(repo)
    catalog_dir.mkdir(parents=True, exist_ok=True)
    (catalog_dir / TEMPLATE).write_text(po_text(dict.fromkeys(used, ""), SOURCE, used), encoding="utf-8")
    missing = {}
    for code in TRANSLATED:
        path = catalog_dir / f"{code}.po"
        old = read_po(path) if path.is_file() else {}
        entries = {msgid: old.get(msgid, "") for msgid in used}
        path.write_text(po_text(entries, code, used), encoding="utf-8")
        missing[code] = sum(1 for value in entries.values() if not value)
    return missing


def fill(code: str, translations: Mapping[str, str], repo: Path = REPO, catalog_dir: Path = CATALOG_DIR) -> int:
    """Grava traduções num catálogo (só de textos que o código usa). Devolve quantas foram gravadas."""
    if code not in TRANSLATED:
        raise ValidationError([Issue(code, f"idioma fora de {', '.join(TRANSLATED)}")])
    used = extract(repo)
    unknown = sorted(set(translations) - set(used))
    if unknown:
        raise ValidationError([Issue(code, f"texto que o código não usa: {msgid!r}") for msgid in unknown])
    path = catalog_dir / f"{code}.po"
    entries = read_po(path) if path.is_file() else {}
    merged = {msgid: entries.get(msgid, "") for msgid in used}
    merged.update(translations)
    path.write_text(po_text(merged, code, used), encoding="utf-8")
    return len(translations)


# --- Uso em tempo de execução ------------------------------------------------------

_warned: set[Path] = set()
# Catálogos em leitura: um erro ao ler um catálogo (ValidationError) traduz a própria mensagem, e
# essa tradução não pode voltar a ler o mesmo catálogo (seria uma recursão sem fim).
_loading: set[tuple[str, Path]] = set()


def load_catalog(code: str, catalog_dir: Path = CATALOG_DIR) -> dict[str, str]:
    """O catálogo de um idioma, para gerar arquivos: um catálogo ilegível é erro."""
    if code == SOURCE:
        return {}
    return read_po(catalog_dir / f"{code}.po")


@cache
def _runtime_catalog(code: str, catalog_dir: Path) -> dict[str, str]:
    """O catálogo, para mostrar mensagens. Um catálogo ilegível não pode impedir o instalador de
    funcionar (nem o desfazer): avisa uma vez, na saída de erros, e mostra os textos em português."""
    path = catalog_dir / f"{code}.po"
    _loading.add((code, catalog_dir))
    try:
        return read_po(path)
    except (OSError, UnicodeDecodeError, ValidationError) as exc:
        if path not in _warned:
            _warned.add(path)
            detail = "; ".join(str(issue) for issue in exc.issues[:3]) if isinstance(exc, ValidationError) else exc
            print(f"Matiz: tradução {path} ilegível ({detail}); textos em português.", file=sys.stderr)
        return {}
    finally:
        _loading.discard((code, catalog_dir))


def translate(text: str, code: str | None = None, catalog_dir: Path | None = None) -> str:
    """O texto no idioma `code` (padrão: o do sistema). Sem tradução, fica o original."""
    chosen = code or language()
    catalog_dir = CATALOG_DIR if catalog_dir is None else catalog_dir
    if chosen == SOURCE or (chosen, catalog_dir) in _loading:
        return text
    return _runtime_catalog(chosen, catalog_dir).get(text) or text


def _(text: str) -> str:
    """Traduz um texto para o idioma do sistema (e o marca para `extract`)."""
    return translate(text)


def N_(text: str) -> str:
    """Marca um texto para `extract` sem traduzi-lo: a tradução vem depois, com `_()`."""
    return text


Catalogs = Mapping[str, Mapping[str, str]]


def load_catalogs(catalog_dir: Path = CATALOG_DIR) -> dict[str, dict[str, str]]:
    """Os catálogos de todos os idiomas traduzidos, para gerar arquivos: ausente ou ilegível é erro."""
    issues: list[Issue] = []
    result: dict[str, dict[str, str]] = {}
    for code in TRANSLATED:
        try:
            result[code] = load_catalog(code, catalog_dir)
        except OSError as exc:
            issues.append(Issue(f"i18n/{code}.po", f"não foi possível ler ({exc.strerror or exc})"))
        except ValidationError as exc:
            issues.extend(exc.issues)
    if issues:
        raise ValidationError(issues)
    return result


def lookup(catalogs: Catalogs) -> Callable[[str, str], str]:
    """`f(texto, idioma)`: a tradução, ou o próprio texto (português, ou sem tradução)."""
    return lambda text, code: (catalogs[code].get(text) or text) if code in catalogs else text


def tables(keys: Iterable[str], catalogs: Catalogs) -> dict[str, dict[str, str]]:
    """Para cada idioma traduzido, a tradução de cada chave (sem tradução, a própria chave)."""
    find = lookup(catalogs)
    return {code: {key: find(key, code) for key in sorted(set(keys))} for code in TRANSLATED}


def all_languages(text: str, catalogs: Catalogs) -> dict[str, str]:
    """O texto em cada idioma, inclusive o português."""
    find = lookup(catalogs)
    return {code: find(text, code) for code in LANGUAGES}


STRINGS_JS = """.pragma library
// Gerado pelo Matiz a partir de i18n/*.po (ADR 0019). Não edite: altere os catálogos.
// t(texto) devolve o texto no idioma do sistema: o primeiro suportado de Qt.locale().uiLanguages;
// nenhum suportado, inglês. O texto em português é a chave.

var tables = @TABLES@;
var supported = @SUPPORTED@;
var chosen = "";

function language() {
    if (chosen === "") {
        var languages = Qt.locale().uiLanguages;
        chosen = "@FALLBACK@";
        for (var i = 0; i < languages.length; ++i) {
            var base = String(languages[i]).split(/[-_.@]/)[0].toLowerCase();
            if (supported.indexOf(base) >= 0) {
                chosen = base;
                break;
            }
        }
    }
    return chosen;
}

function t(text) {
    var code = language();
    if (code === "@SOURCE@")
        return text;
    var table = tables[code];
    return table && table[text] ? table[text] : text;
}
"""


STRINGS_FILE = "Strings.js"
STRINGS_IMPORT = re.compile(r'^import\s+"Strings\.js"\s+as\s+S\s*$', re.MULTILINE)


def strings_js(keys: Iterable[str], catalogs: Catalogs) -> str:
    """A biblioteca QML `Strings.js` com as traduções de `keys`: `S.t(texto)` escolhe pelo idioma do sistema."""
    data = json.dumps(tables(keys, catalogs), ensure_ascii=False, sort_keys=True, indent=1)
    return (
        STRINGS_JS.replace("@TABLES@", data)
        .replace("@SUPPORTED@", json.dumps(list(LANGUAGES)))
        .replace("@FALLBACK@", FALLBACK)
        .replace("@SOURCE@", SOURCE)
    )
