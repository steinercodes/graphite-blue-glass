"""Planejamento, verificação e escrita dos artefatos gerados.

Fluxo: tokens validados -> renderização de todos os componentes em memória ->
validação da saída -> escrita. Se qualquer etapa falhar, nada é escrito.

O diretório de saída recebe um `manifest.json` com o hash de cada arquivo. Ele
permite: (1) remover só arquivos gerados antes por este projeto; (2) detectar
arquivos gerados que foram editados à mão, que não são sobrescritos sem
`force`; (3) recusar diretórios que não foram criados pelo gerador.
"""

from __future__ import annotations

import configparser
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from matiz import __version__, apptheme, cursors, frames, i18n, icons, kvantum, svgraster
from matiz.errors import Issue, MatizError, UnsafePathError, ValidationError
from matiz.fsutil import atomic_write, check_output_dir, join_inside, safe_relative
from matiz.i18n import N_, _
from matiz.render import render
from matiz.themes import check_slug, check_unique_ids
from matiz.tokens import Tokens, read_toml
from matiz.validators import contrast

MANIFEST = "manifest.json"
THEME_INFO = "theme.json"
MANIFEST_GENERATOR = "matiz"
# O nome de antes do Matiz (ADR 0017): um build gerado antes da troca continua sendo deste gerador.
LEGACY_MANIFEST_GENERATORS = frozenset({"graphite-blue-glass/gbg"})
FORMATS = ("kconfig", "svg", "json", "js", "qml")
_SVG_NS = "{http://www.w3.org/2000/svg}"
_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
_OUTPUT_FIELDS = re.compile(r"\{(\w+)\}")
# Converte os SVGs de um tema de cursores nos arquivos XCursor (cursors.render_xcursors).
XcursorRenderer = Callable[[cursors.CursorTheme, Tokens, dict[str, str]], dict[str, bytes]]
# Desenha um SVG em PNG em cada tamanho (svgraster.render_pngs): svg, tamanhos, origem p/ erros.
RasterRenderer = Callable[[str, list[tuple[int, int]], str], dict[tuple[int, int], bytes]]


@dataclass(frozen=True)
class Component:
    id: str
    template: PurePosixPath
    output: str
    format: str


@dataclass(frozen=True)
class Asset:
    """Arquivo de terceiros copiado sem alteração (fontes), conferido por sha256."""

    id: str
    source: PurePosixPath
    output: str
    sha256: str


@dataclass
class Plan:
    """Arquivos a gerar: caminho relativo (POSIX) -> conteúdo."""

    files: dict[str, bytes] = field(default_factory=dict)

    def manifest_bytes(self) -> bytes:
        data = {
            "generator": MANIFEST_GENERATOR,
            "version": __version__,
            "files": {path: _sha256(content) for path, content in sorted(self.files.items())},
        }
        return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_components(src_dir: Path) -> list[Component]:
    data = read_toml(src_dir / "components.toml")
    known = {"component", "frameset", "asset", "bundle", "raster", "kvantum", "icontheme", "apptheme", "cursortheme"}
    unknown_tables = sorted(set(data) - known)
    if unknown_tables:
        raise ValidationError(
            [Issue("components.toml", _("tabelas desconhecidas: {tables}").format(tables=unknown_tables))]
        )
    items = data.get("component")
    issues: list[Issue] = []
    if not isinstance(items, list) or not items:
        raise ValidationError([Issue("components.toml", _("deve conter ao menos um [[component]]"))])
    components: list[Component] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        where = f"components.toml[{index}]"
        if not isinstance(item, dict) or set(item) != {"id", "template", "output", "format"}:
            issues.append(Issue(where, _("precisa exatamente de id, template, output e format")))
            continue
        if not all(isinstance(item[key], str) for key in item):
            issues.append(Issue(where, _("todos os campos devem ser texto")))
            continue
        if item["id"] in seen:
            issues.append(Issue(where, _("id duplicado {id!r}").format(id=item["id"])))
        seen.add(item["id"])
        if item["format"] not in FORMATS:
            issues.append(Issue(where, _("formato desconhecido {format!r}").format(format=item["format"])))
        unknown = set(_OUTPUT_FIELDS.findall(item["output"])) - {"id", "mode"}
        if unknown:
            issues.append(Issue(where, _("campos desconhecidos em output: {fields}").format(fields=sorted(unknown))))
        try:
            template = safe_relative(item["template"])
            safe_relative(_OUTPUT_FIELDS.sub("x", item["output"]))
        except UnsafePathError as exc:
            issues.append(Issue(where, str(exc)))
            continue
        if not (src_dir / template).is_file():
            issues.append(Issue(where, _("template inexistente src/{template}").format(template=template)))
            continue
        components.append(Component(item["id"], template, item["output"], item["format"]))
    if issues:
        raise ValidationError(issues)
    return components


def load_assets(src_dir: Path, vendor_dir: Path) -> tuple[list[Asset], dict[str, bytes], list[Issue]]:
    """Lê `[[asset]]` de components.toml e o conteúdo de cada um em `vendor_dir`, conferindo o sha256."""
    items = read_toml(src_dir / "components.toml").get("asset", [])
    if not isinstance(items, list):
        return [], {}, [Issue("components.toml", _("asset deve ser uma lista de [[asset]]"))]
    assets: list[Asset] = []
    contents: dict[str, bytes] = {}
    issues: list[Issue] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        where = f"components.toml asset[{index}]"
        if not isinstance(item, dict) or set(item) != {"id", "source", "output", "sha256"}:
            issues.append(Issue(where, _("precisa exatamente de id, source, output e sha256")))
            continue
        if not all(isinstance(item[key], str) for key in item):
            issues.append(Issue(where, _("todos os campos devem ser texto")))
            continue
        if item["id"] in seen:
            issues.append(Issue(where, _("id duplicado {id!r}").format(id=item["id"])))
        seen.add(item["id"])
        if re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is None:
            issues.append(Issue(where, _("sha256 deve ter 64 dígitos hexadecimais minúsculos")))
            continue
        try:
            source = safe_relative(item["source"])
            output = str(safe_relative(item["output"]))
        except UnsafePathError as exc:
            issues.append(Issue(where, str(exc)))
            continue
        path = vendor_dir / source
        if path.is_symlink() or not path.is_file():
            issues.append(Issue(where, _("arquivo inexistente vendor/{source}").format(source=source)))
            continue
        data = path.read_bytes()
        if _sha256(data) != item["sha256"]:
            message = _("vendor/{source} difere do sha256 registrado; o arquivo mudou ou está corrompido").format(
                source=source
            )
            issues.append(Issue(where, message))
            continue
        assets.append(Asset(item["id"], source, output, item["sha256"]))
        contents[item["id"]] = data
    return assets, contents, issues


@dataclass(frozen=True)
class Raster:
    """Um SVG de src/ desenhado em PNG nos tamanhos pedidos (`{size}` no output vira LxA)."""

    id: str
    template: PurePosixPath
    output: str
    sizes: tuple[tuple[int, int], ...]


def load_rasters(src_dir: Path) -> tuple[list[Raster], list[Issue]]:
    items = read_toml(src_dir / "components.toml").get("raster", [])
    if not isinstance(items, list):
        return [], [Issue("components.toml", _("raster deve ser uma lista de [[raster]]"))]
    rasters: list[Raster] = []
    issues: list[Issue] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        where = f"components.toml raster[{index}]"
        if not isinstance(item, dict) or set(item) != {"id", "template", "output", "sizes"}:
            issues.append(Issue(where, _("precisa exatamente de id, template, output e sizes")))
            continue
        if not all(isinstance(item[key], str) for key in ("id", "template", "output")):
            issues.append(Issue(where, _("id, template e output devem ser texto")))
            continue
        sizes = item["sizes"]
        pattern = r"([1-9][0-9]{1,4})x([1-9][0-9]{1,4})"
        listed = sizes if isinstance(sizes, list) else []
        parsed = [re.fullmatch(pattern, s) if isinstance(s, str) else None for s in listed]
        if not parsed or None in parsed:
            issues.append(Issue(where, _('sizes deve ser uma lista como ["2560x1080"]')))
            continue
        if item["id"] in seen:
            issues.append(Issue(where, _("id duplicado {id!r}").format(id=item["id"])))
        seen.add(item["id"])
        unknown = set(_OUTPUT_FIELDS.findall(item["output"])) - {"id", "size"}
        if unknown or "{size}" not in item["output"] or not item["output"].endswith(".png"):
            issues.append(Issue(where, _("output precisa de {size}, terminar em .png e só usar {id} e {size}")))
            continue
        try:
            template = safe_relative(item["template"])
            safe_relative(_OUTPUT_FIELDS.sub("x", item["output"]))
        except UnsafePathError as exc:
            issues.append(Issue(where, str(exc)))
            continue
        if not (src_dir / template).is_file():
            issues.append(Issue(where, _("template inexistente src/{template}").format(template=template)))
            continue
        size_list = tuple((int(m.group(1)), int(m.group(2))) for m in parsed if m is not None)
        rasters.append(Raster(item["id"], template, item["output"], size_list))
    return rasters, issues


def validate_raster(svg: str, sizes: tuple[tuple[int, int], ...], where: str) -> list[Issue]:
    """O SVG tem de ter viewBox, e cada tamanho, a proporção dele (o desenho não é recortado)."""
    issues = validate_svg(svg, where)
    if issues:
        return issues
    box = (ET.fromstring(svg).get("viewBox") or "").split()
    if len(box) != 4:
        return [Issue(where, _("o SVG desenhado em PNG precisa de viewBox"))]
    ratio = float(box[2]) / float(box[3])
    for width, height in sizes:
        if abs(width / height - ratio) > 0.005:
            issues.append(
                Issue(
                    where,
                    _("{size} não tem a proporção do desenho ({box})").format(
                        size=f"{width}x{height}", box=f"{box[2]}x{box[3]}"
                    ),
                )
            )
    return issues


# Extensão -> formato dos arquivos de um bundle (depois de tirar o `.in`).
BUNDLE_FORMATS = {".qml": "qml", ".json": "json", ".xml": "xml", ".svg": "svg", ".js": "js"}


@dataclass(frozen=True)
class Bundle:
    """Uma pasta inteira de src/ (por exemplo, um plasmoid). `.in` é renderizado; o resto, copiado."""

    id: str
    sources: tuple[PurePosixPath, ...]
    output: str


def load_bundles(src_dir: Path) -> tuple[list[Bundle], list[Issue]]:
    items = read_toml(src_dir / "components.toml").get("bundle", [])
    if not isinstance(items, list):
        return [], [Issue("components.toml", _("bundle deve ser uma lista de [[bundle]]"))]
    bundles: list[Bundle] = []
    issues: list[Issue] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        where = f"components.toml bundle[{index}]"
        if not isinstance(item, dict) or set(item) != {"id", "sources", "output"}:
            issues.append(Issue(where, _("precisa exatamente de id, sources e output")))
            continue
        sources = item["sources"]
        if not isinstance(item["id"], str) or not isinstance(item["output"], str):
            issues.append(Issue(where, _("id e output devem ser texto")))
            continue
        if not isinstance(sources, list) or not sources or not all(isinstance(s, str) for s in sources):
            issues.append(Issue(where, _("sources deve ser uma lista de pastas de src/")))
            continue
        if item["id"] in seen:
            issues.append(Issue(where, _("id duplicado {id!r}").format(id=item["id"])))
        seen.add(item["id"])
        try:
            paths = tuple(safe_relative(source) for source in sources)
            safe_relative(item["output"])
        except UnsafePathError as exc:
            issues.append(Issue(where, str(exc)))
            continue
        missing = [str(path) for path in paths if not (src_dir / path).is_dir()]
        if missing:
            issues.append(Issue(where, _("pasta inexistente em src/: {folders}").format(folders=", ".join(missing))))
            continue
        bundles.append(Bundle(item["id"], paths, item["output"]))
    return bundles, issues


def _bundle_files(src_dir: Path, bundle: Bundle) -> tuple[dict[str, Path], list[Issue]]:
    """Arquivos do bundle: caminho de saída (sem `.in`) -> arquivo de origem. Nome repetido entre pastas é erro."""
    files: dict[str, Path] = {}
    issues: list[Issue] = []
    for source in bundle.sources:
        root = src_dir / source
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                issues.append(
                    Issue(
                        f"src/{source}",
                        _("link simbólico não é aceito: {path}").format(path=path.relative_to(src_dir)),
                    )
                )
                continue
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix().removesuffix(".in")
            if relative in files:
                issues.append(
                    Issue(f"bundle {bundle.id}", _("{path} aparece em mais de uma pasta").format(path=relative))
                )
                continue
            files[relative] = path
    return files, issues


def validate_kconfig(text: str, where: str) -> list[Issue]:
    """Confere a sintaxe KConfig: seções e chaves únicas, toda linha reconhecível."""
    issues: list[Issue] = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.fullmatch(r"\[[^\[\]]+\](\[[^\[\]]+\])*", stripped):
            continue
        # "/" e "+" aparecem nas chaves de tipos MIME (mimeapps.list: inode/directory, image/svg+xml).
        if re.fullmatch(r"[A-Za-z0-9_\-\[\]@./+]+=.*", stripped):
            continue
        issues.append(Issue(f"{where}:{number}", _("linha KConfig inválida: {line!r}").format(line=stripped)))
    parser = configparser.ConfigParser(interpolation=None, strict=True, delimiters=("=",), comment_prefixes=("#",))
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        parser.read_string(text, source=where)
    except configparser.Error as exc:
        issues.append(Issue(where, _("KConfig inválido: {error}").format(error=str(exc).replace("\n", " "))))
    return issues


def validate_svg(text: str, where: str) -> list[Issue]:
    """XML bem-formado, raiz <svg> e nenhum conteúdo ativo ou referência externa."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return [Issue(where, _("SVG malformado: {error}").format(error=exc))]
    issues: list[Issue] = []
    if root.tag != f"{_SVG_NS}svg":
        issues.append(Issue(where, _("raiz deve ser <svg>, não {tag}").format(tag=root.tag)))
    ids: set[str] = set()
    for element in root.iter():
        tag = element.tag.removeprefix(_SVG_NS)
        if tag in {"script", "foreignObject"}:
            issues.append(Issue(where, _("elemento proibido <{tag}>").format(tag=tag)))
        element_id = element.get("id")
        if element_id is not None:
            if element_id in ids:
                issues.append(Issue(where, _("id duplicado {id!r}").format(id=element_id)))
            ids.add(element_id)
        for name, value in element.attrib.items():
            if name.startswith("on"):
                issues.append(Issue(where, _("atributo de evento proibido {name!r}").format(name=name)))
            if name in {"href", _XLINK_HREF} and not value.startswith("#"):
                issues.append(Issue(where, _("referência externa proibida {value!r}").format(value=value)))
    for element in root.iter():
        for name in ("href", _XLINK_HREF):
            target = element.get(name)
            if target is not None and target.startswith("#") and target[1:] not in ids:
                issues.append(Issue(where, _("referência interna inexistente {target!r}").format(target=target)))
        for value in element.attrib.values():
            for ref in re.findall(r"url\(#([^)]+)\)", value):
                if ref not in ids:
                    issues.append(Issue(where, _("{reference} inexistente").format(reference=f"url(#{ref})")))
    return issues


def validate_js(text: str, where: str) -> list[Issue]:
    """Checagem leve de um script do Plasma: chaves, colchetes e parênteses equilibrados fora de textos.

    A execução real é testada contra uma API simulada (tests/test_layout_script.py).
    """
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []
    quote: str | None = None
    line = 1
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\n":
            line += 1
        if quote:
            if char == "\\":
                index += 1
            elif char == quote:
                quote = None
            elif char == "\n" and quote != "`":  # só a crase (template) atravessa linhas
                return [Issue(f"{where}:{line - 1}", _("texto não fechado"))]
        elif text.startswith("//", index):
            end = text.find("\n", index)
            index = len(text) if end == -1 else end
            continue
        elif text.startswith("/*", index):
            end = text.find("*/", index + 2)
            if end == -1:
                return [Issue(f"{where}:{line}", _("comentário /* não fechado"))]
            line += text.count("\n", index, end)
            index = end + 2
            continue
        elif char in "\"'`":
            quote = char
        elif char in "([{":
            stack.append((char, line))
        elif char in pairs:
            if not stack or stack[-1][0] != pairs[char]:
                return [Issue(f"{where}:{line}", _("{char!r} sem abertura correspondente").format(char=char))]
            stack.pop()
        index += 1
    if quote:
        return [Issue(where, _("texto não fechado no fim do arquivo"))]
    if stack:
        char, opened = stack[-1]
        return [Issue(f"{where}:{opened}", _("{char!r} não fechado").format(char=char))]
    return []


def validate_xml(text: str, where: str) -> list[Issue]:
    try:
        ET.fromstring(text)
    except ET.ParseError as exc:
        return [Issue(where, _("XML inválido: {error}").format(error=exc))]
    return []


def validate_json(text: str, where: str) -> list[Issue]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [Issue(where, _("JSON inválido: {error}").format(error=exc))]
    return [] if isinstance(data, dict) else [Issue(where, _("a raiz do JSON deve ser um objeto"))]


def validate_frame(text: str, where: str, variant: str) -> list[Issue]:
    """SVG válido e com todos os elementos que o Plasma procura numa moldura."""
    issues = validate_svg(text, where)
    if issues:
        return issues
    ids = {element.get("id") for element in ET.fromstring(text).iter()}
    missing = sorted(frames.required_ids(variant) - ids)
    if missing:
        issues.append(Issue(where, _("elementos ausentes: {elements}").format(elements=", ".join(missing))))
    return issues


def _localized(
    name: str, template: str, text: str, namespace: Mapping[str, object], source: str, catalogs: i18n.Catalogs
) -> str:
    """Um metadata.json ou metadata.desktop com os nomes e descrições em cada idioma (ADR 0019)."""
    if name not in i18n.METADATA_NAMES:
        return text
    return i18n.localize_metadata(
        template,
        text,
        i18n.metadata_kind(name),
        i18n.lookup(catalogs),
        lambda marker: render(marker, namespace, source),
    )


def _strings_files(
    files: Mapping[str, bytes], mode: str, catalogs: i18n.Catalogs
) -> tuple[dict[str, bytes], list[Issue]]:
    """Um Strings.js em cada pasta de QML que o importa, com as traduções dos textos das QML da pasta.

    Uma QML com `S.t(...)` precisa de `import "Strings.js" as S`; o arquivo é gerado, nunca escrito à mão.
    """
    keys: dict[str, set[str]] = {}
    importers: set[str] = set()
    issues: list[Issue] = []
    for relative, data in files.items():
        path = PurePosixPath(relative)
        if not relative.startswith(f"{mode}/") or path.suffix not in (".qml", ".js"):
            continue
        folder = str(path.parent)
        if path.name == i18n.STRINGS_FILE:
            issues.append(
                Issue(
                    relative, _("{file} é gerado dos catálogos; não o escreva em src/").format(file=i18n.STRINGS_FILE)
                )
            )
            continue
        text = data.decode("utf-8")
        try:
            found = i18n.qml_keys(text, relative)
        except ValidationError as exc:
            issues.extend(exc.issues)
            continue
        imports = bool(i18n.STRINGS_IMPORT.search(text))
        if found and not imports:
            issues.append(Issue(relative, _('usa S.t(...) sem import "{file}" as S').format(file=i18n.STRINGS_FILE)))
        if imports:
            importers.add(folder)
        keys.setdefault(folder, set()).update(found)
    result = {
        f"{folder}/{i18n.STRINGS_FILE}": i18n.strings_js(keys.get(folder, set()), catalogs).encode("utf-8")
        for folder in sorted(importers)
    }
    for relative, data in result.items():
        issues.extend(validate_js(data.decode("utf-8"), relative))
    return result, issues


def plan(
    tokens: Tokens,
    src_dir: Path,
    vendor_dir: Path | None = None,
    *,
    xcursor: XcursorRenderer | None = None,
    raster: RasterRenderer | None = None,
) -> Plan:
    """Renderiza e valida todos os artefatos em memória. `vendor_dir` padrão: `vendor/` ao lado de `src/`.

    Os temas de cursores saem sempre em SVG (o que o KWin usa no Wayland). Os arquivos XCursor,
    para aplicativos X11 e GTK3, só saem com `xcursor`: a conversão chama ferramentas externas
    (`cursors.render_xcursors`), então `matiz build` e o editor a pedem e `matiz validate`, não.
    Do mesmo jeito, os PNG de `[[raster]]` só saem com `raster` (`svgraster.render_pngs`); o mesmo
    SVG no mesmo tamanho é desenhado uma vez só, para todos os modos e saídas.
    """
    issues = contrast.check(tokens)
    catalogs = i18n.load_catalogs()
    components = load_components(src_dir)
    assets, asset_data, asset_issues = load_assets(src_dir, vendor_dir or src_dir.parent / "vendor")
    issues.extend(asset_issues)
    bundles, bundle_issues = load_bundles(src_dir)
    issues.extend(bundle_issues)
    rasters, raster_issues = load_rasters(src_dir)
    issues.extend(raster_issues)
    drawn: dict[tuple[str, tuple[int, int]], bytes] = {}
    bundle_files: list[tuple[Bundle, dict[str, Path]]] = []
    for bundle in bundles:
        files, file_issues = _bundle_files(src_dir, bundle)
        issues.extend(file_issues)
        bundle_files.append((bundle, files))
    raw_framesets = read_toml(src_dir / "components.toml").get("frameset", [])
    if not isinstance(raw_framesets, list):
        raise ValidationError([Issue("components.toml", _("frameset deve ser uma lista de [[frameset]]"))])
    framesets = frames.load_framesets(src_dir, raw_framesets, tokens)
    raw_kvantum = read_toml(src_dir / "components.toml").get("kvantum", [])
    if not isinstance(raw_kvantum, list):
        raise ValidationError([Issue("components.toml", _("kvantum deve ser uma lista de [[kvantum]]"))])
    kvantum_specs = kvantum.load_kvantum(src_dir, raw_kvantum, tokens)
    raw_icons = read_toml(src_dir / "components.toml").get("icontheme", [])
    if not isinstance(raw_icons, list):
        raise ValidationError([Issue("components.toml", _("icontheme deve ser uma lista de [[icontheme]]"))])
    icon_themes = icons.load_icon_themes(src_dir, raw_icons, tokens)
    raw_apps = read_toml(src_dir / "components.toml").get("apptheme", [])
    if not isinstance(raw_apps, list):
        raise ValidationError([Issue("components.toml", _("apptheme deve ser uma lista de [[apptheme]]"))])
    app_themes = apptheme.load_app_themes(src_dir, raw_apps)
    raw_cursors = read_toml(src_dir / "components.toml").get("cursortheme", [])
    if not isinstance(raw_cursors, list):
        raise ValidationError([Issue("components.toml", _("cursortheme deve ser uma lista de [[cursortheme]]"))])
    cursor_themes = cursors.load_cursor_themes(src_dir, raw_cursors, tokens)
    # Os cursores são iguais nos dois modos: renderizados (e convertidos) uma vez só.
    cursor_files: dict[str, bytes] = {}
    for cursor_theme in cursor_themes:
        scalable = cursors.render_scalable(cursor_theme, tokens)
        for relative_output, text in scalable.items():
            if relative_output.endswith(".svg"):
                issues.extend(validate_svg(text, relative_output))
            elif relative_output.endswith(".json"):
                issues.extend(cursors.validate_metadata(text, relative_output))
            else:
                issues.extend(validate_kconfig(text, relative_output))
            cursor_files[safe_relative(relative_output).as_posix()] = text.encode("utf-8")
        if xcursor is not None and not issues:
            converted = xcursor(cursor_theme, tokens, scalable)
            issues.extend(cursors.validate_xcursors(cursor_theme, tokens, converted))
            for relative_output, data in converted.items():
                cursor_files[safe_relative(relative_output).as_posix()] = data
    result = Plan()
    for mode in sorted(tokens.modes):
        for frameset in framesets:
            for relative_output, text in frames.render_frameset(frameset, tokens, mode).items():
                relative = f"{mode}/{safe_relative(relative_output)}"
                variant = next(
                    (v for v, p in frames.VARIANTS.items() if p and f"/{p}" in f"/{relative_output}"), "base"
                )
                issues.extend(validate_frame(text, relative, variant))
                if relative in result.files:
                    issues.append(Issue(relative, _("saída duplicada")))
                result.files[relative] = text.encode("utf-8")
        namespace = tokens.namespace(mode)
        kvantum_svgs: dict[str, str] = {}
        for spec in kvantum_specs:
            namespace.update(kvantum.namespace(spec, tokens))
            for relative_output, text in kvantum.render_kvantum(spec, tokens, mode).items():
                relative = f"{mode}/{safe_relative(relative_output)}"
                issues.extend(validate_svg(text, relative))
                if relative in result.files:
                    issues.append(Issue(relative, _("saída duplicada")))
                result.files[relative] = text.encode("utf-8")
                kvantum_svgs[relative] = text
        for theme in icon_themes:
            for relative_output, text in icons.render_icon_theme(theme, tokens).items():
                relative = f"{mode}/{safe_relative(relative_output)}"
                if relative.endswith(".svg"):
                    issues.extend(validate_svg(text, relative))
                else:
                    issues.extend(validate_kconfig(text, relative))
                if relative in result.files:
                    issues.append(Issue(relative, _("saída duplicada")))
                result.files[relative] = text.encode("utf-8")
        for app in app_themes:
            for relative_output, text in apptheme.render_app_theme(app, tokens, mode).items():
                relative = f"{mode}/{safe_relative(relative_output)}"
                issues.extend(validate_json(text, relative))
                if relative in result.files:
                    issues.append(Issue(relative, _("saída duplicada")))
                result.files[relative] = text.encode("utf-8")
        for component in components:
            source = f"src/{component.template}"
            template = (src_dir / component.template).read_text(encoding="utf-8")
            try:
                text = render(template, namespace, source)
            except ValidationError as exc:
                issues.extend(exc.issues)
                continue
            output = component.output.format(id=tokens.id, mode=tokens.modes[mode].title)
            relative = f"{mode}/{safe_relative(output)}"
            text = _localized(PurePosixPath(output).name, template, text, namespace, source, catalogs)
            if relative in result.files:
                issues.append(Issue(source, _("saída duplicada {path}").format(path=relative)))
            if component.format == "kconfig":
                issues.extend(validate_kconfig(text, relative))
            elif component.format == "svg":
                issues.extend(validate_svg(text, relative))
            elif component.format in ("js", "qml"):
                issues.extend(validate_js(text, relative))
            elif component.format == "json":
                issues.extend(validate_json(text, relative))
            result.files[relative] = text.encode("utf-8")
        for bundle, files in bundle_files:
            for relative_output, path in files.items():
                source = f"src/{path.relative_to(src_dir).as_posix()}"
                relative = f"{mode}/{safe_relative(bundle.output.format(id=tokens.id))}/{relative_output}"
                fmt = BUNDLE_FORMATS.get(PurePosixPath(relative_output).suffix)
                if fmt is None:
                    issues.append(Issue(source, _("extensão sem validador; use .qml, .json, .xml, .svg ou .js")))
                    continue
                template = path.read_text(encoding="utf-8")
                text = template
                if path.name.endswith(".in"):
                    try:
                        text = render(template, namespace, source)
                    except ValidationError as exc:
                        issues.extend(exc.issues)
                        continue
                text = _localized(PurePosixPath(relative_output).name, template, text, namespace, source, catalogs)
                if fmt in ("qml", "js"):
                    issues.extend(validate_js(text, relative))
                elif fmt == "json":
                    issues.extend(validate_json(text, relative))
                elif fmt == "xml":
                    issues.extend(validate_xml(text, relative))
                else:
                    issues.extend(validate_svg(text, relative))
                if relative in result.files:
                    issues.append(Issue(source, _("saída duplicada {path}").format(path=relative)))
                result.files[relative] = text.encode("utf-8")
        strings, strings_issues = _strings_files(result.files, mode, catalogs)
        issues.extend(strings_issues)
        for relative, data in strings.items():
            if relative in result.files:
                issues.append(Issue(relative, _("saída duplicada")))
            result.files[relative] = data
        for drawing in rasters:
            source = f"src/{drawing.template}"
            try:
                svg = render((src_dir / drawing.template).read_text(encoding="utf-8"), namespace, source)
            except ValidationError as exc:
                issues.extend(exc.issues)
                continue
            found = validate_raster(svg, drawing.sizes, f"{source} ({drawing.id})")
            issues.extend(found)
            if found or raster is None:
                continue
            key = _sha256(svg.encode("utf-8"))
            missing = [size for size in drawing.sizes if (key, size) not in drawn]
            if missing and not issues:
                for size, data in raster(svg, missing, source).items():
                    drawn[(key, size)] = data
            for width, height in drawing.sizes:
                data = drawn.get((key, (width, height)), b"")
                relative = f"{mode}/{safe_relative(drawing.output.format(id=tokens.id, size=f'{width}x{height}'))}"
                if not issues and svgraster.png_size(data) != (width, height):
                    issues.append(
                        Issue(relative, _("o desenho não gerou um PNG de {size}").format(size=f"{width}x{height}"))
                    )
                if relative in result.files:
                    issues.append(Issue(source, _("saída duplicada {path}").format(path=relative)))
                result.files[relative] = data
        # O .kvconfig ao lado de cada SVG do Kvantum só pode citar elementos que o SVG tem.
        for relative, svg_text in kvantum_svgs.items():
            config_path = relative.removesuffix(".svg") + ".kvconfig"
            config = result.files.get(config_path)
            if config is None:
                issues.append(Issue(relative, _("falta {path}, gerado por um [[component]]").format(path=config_path)))
            else:
                issues.extend(kvantum.validate_theme(config.decode("utf-8"), svg_text, config_path))
        for relative_output, data in cursor_files.items():
            relative = f"{mode}/{relative_output}"
            if relative in result.files:
                issues.append(Issue(relative, _("saída duplicada")))
            result.files[relative] = data
        for asset in assets:
            relative = f"{mode}/{safe_relative(asset.output.format(id=tokens.id))}"
            if relative in result.files:
                issues.append(
                    Issue(f"components.toml asset {asset.id}", _("saída duplicada {path}").format(path=relative))
                )
            result.files[relative] = asset_data[asset.id]
    if issues:
        raise ValidationError(issues)
    return result


def plan_themes(
    themes: Mapping[str, Tokens],
    src_dir: Path,
    vendor_dir: Path | None = None,
    *,
    xcursor: XcursorRenderer | None = None,
    raster: RasterRenderer | None = None,
) -> Plan:
    """Vários temas num build só (ADR 0018): `<tema>/<modo>/...` e `<tema>/theme.json` de cada um."""
    check_unique_ids(themes)
    result = Plan()
    for slug, tokens in sorted(themes.items()):
        single = plan(tokens, src_dir, vendor_dir, xcursor=xcursor, raster=raster)
        for path, data in single.files.items():
            result.files[f"{check_slug(slug)}/{path}"] = data
        result.files[f"{slug}/{THEME_INFO}"] = theme_info_bytes(slug, tokens)
    return result


def theme_info_bytes(slug: str, tokens: Tokens) -> bytes:
    """O que o instalador e o editor leem do tema sem os tokens: pasta, nome e id."""
    data = {"slug": slug, "name": tokens.name, "id": tokens.id}
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def read_manifest(out: Path) -> dict[str, str] | None:
    """Lê o manifesto de um diretório de build; `None` se não houver. Recusa manifestos alheios."""
    path = out / MANIFEST
    if not path.exists():
        return None
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MatizError(
            _("{path}: manifesto ilegível ({error}); recuse-se a usar este diretório").format(path=path, error=exc)
        ) from None
    files = data.get("files") if isinstance(data, dict) else None
    if (
        not isinstance(data, dict)
        or data.get("generator") not in {MANIFEST_GENERATOR, *LEGACY_MANIFEST_GENERATORS}
        or not isinstance(files, dict)
        or not all(isinstance(k, str) and isinstance(v, str) for k, v in files.items())
    ):
        raise MatizError(_("{path}: manifesto não pertence ao gerador do Matiz").format(path=path))
    for name in files:
        safe_relative(name)
    return dict(files)


@dataclass(frozen=True)
class Difference:
    path: str
    kind: str  # "ausente", "alterado", "obsoleto", "editado à mão"

    def __str__(self) -> str:
        return _("{kind}: {path}").format(kind=_(self.kind), path=self.path)


def diff(result: Plan, out: Path) -> list[Difference]:
    """Compara o plano com o conteúdo do diretório de saída, sem escrever nada."""
    previous = read_manifest(out) if out.exists() else None
    differences: list[Difference] = []
    for path, content in sorted(result.files.items()):
        target = join_inside(out, PurePosixPath(path))
        if not target.is_file():
            differences.append(Difference(path, N_("ausente")))
            continue
        current = target.read_bytes()
        if current != content:
            edited = previous is not None and path in previous and _sha256(current) != previous[path]
            differences.append(Difference(path, N_("editado à mão") if edited else N_("alterado")))
    for path in sorted(set(previous or {}) - set(result.files)):
        if join_inside(out, PurePosixPath(path)).exists():
            differences.append(Difference(path, N_("obsoleto")))
    manifest = out / MANIFEST
    if not manifest.is_file() or manifest.read_bytes() != result.manifest_bytes():
        differences.append(Difference(MANIFEST, N_("alterado") if manifest.is_file() else N_("ausente")))
    return differences


def write(result: Plan, out: Path, repo_root: Path, *, force: bool = False) -> list[Difference]:
    """Aplica o plano em `out` e devolve o que mudou.

    Recusa diretórios não vazios sem manifesto do gerador e arquivos gerados
    editados à mão (a menos que `force`).
    """
    out = check_output_dir(out, repo_root)
    if out.exists() and not out.is_dir():
        raise UnsafePathError(_("{out}: existe e não é um diretório").format(out=out))
    if out.exists() and any(out.iterdir()) and not (out / MANIFEST).is_file():
        raise UnsafePathError(
            _("{out}: diretório não vazio que não foi criado pelo gerador; escolha outro destino").format(out=out)
        )
    changes = diff(result, out)
    edited = [change for change in changes if change.kind == "editado à mão"]
    if edited and not force:
        listing = ", ".join(change.path for change in edited)
        raise MatizError(
            _("arquivos gerados foram editados à mão: {files}. Use --force para sobrescrever.").format(files=listing)
        )

    for change in changes:
        if change.path == MANIFEST:
            continue
        target = join_inside(out, PurePosixPath(change.path))
        if change.kind == "obsoleto":
            if target.is_symlink() or not target.is_file():
                raise UnsafePathError(
                    _("{target}: listado no manifesto, mas não é um arquivo comum").format(target=target)
                )
            target.unlink()
            _remove_empty_parents(target.parent, out)
        else:
            atomic_write(target, result.files[change.path])
    if changes:
        atomic_write(out / MANIFEST, result.manifest_bytes())
    return [change for change in changes if change.path != MANIFEST]


def _remove_empty_parents(directory: Path, stop: Path) -> None:
    while directory != stop and directory.is_relative_to(stop) and not any(directory.iterdir()):
        directory.rmdir()
        directory = directory.parent
