"""Integração: geração completa em diretórios temporários."""

import configparser
import json
from pathlib import Path

import pytest

from matiz import build
from matiz.errors import MatizError, UnsafePathError, ValidationError
from matiz.tokens import Tokens
from tests.conftest import REPO_ROOT, SRC_DIR

EXPECTED = {
    "glass/color-schemes/GraphiteBlueGlass.colors",
    "glass/konsole/GraphiteBlueGlass.colorscheme",
    "solid/color-schemes/GraphiteBlueSolid.colors",
    "solid/konsole/GraphiteBlueSolid.colorscheme",
    "glass/preview/GraphiteBlueGlass.svg",
    "solid/preview/GraphiteBlueSolid.svg",
}


def _kconfig(data: bytes) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(data.decode("utf-8"))
    return parser


@pytest.fixture
def plan(tokens: Tokens) -> build.Plan:
    return build.plan(tokens, SRC_DIR)


def test_plan_contains_both_modes(plan: build.Plan) -> None:
    assert set(plan.files) >= EXPECTED
    assert {path.split("/", 1)[0] for path in plan.files} == {"glass", "solid"}
    glass = {path.split("/", 1)[1] for path in plan.files if path.startswith("glass/")}
    solid = {path.split("/", 1)[1].replace("Solid", "Glass") for path in plan.files if path.startswith("solid/")}
    assert glass == solid, "os dois modos geram os mesmos arquivos"


def test_color_scheme_maps_tokens(plan: build.Plan, tokens: Tokens) -> None:
    scheme = _kconfig(plan.files["glass/color-schemes/GraphiteBlueGlass.colors"])
    assert scheme["General"]["ColorScheme"] == "GraphiteBlueGlass"
    assert scheme["General"]["Name"] == "Graphite Blue Glass"
    assert scheme["Colors:View"]["BackgroundNormal"] == tokens.colors["color.surface.view"].kde_rgb
    assert scheme["Colors:Selection"]["BackgroundNormal"] == tokens.colors["color.selection.background"].kde_rgb
    assert "Colors:Header][Inactive" in scheme.sections()


def test_glass_and_solid_share_identity(plan: build.Plan) -> None:
    glass = _kconfig(plan.files["glass/color-schemes/GraphiteBlueGlass.colors"])
    solid = _kconfig(plan.files["solid/color-schemes/GraphiteBlueSolid.colors"])
    assert glass.sections() == solid.sections()
    for section in glass.sections():
        if section != "General":
            # O material (alfa) é a única diferença permitida entre os modos.
            assert _rgb_only(glass[section]) == _rgb_only(solid[section]), section


def _rgb_only(section: configparser.SectionProxy) -> dict[str, str]:
    return {key: ",".join(value.split(",")[:3]) for key, value in section.items()}


def test_header_alpha_follows_glass_level(plan: build.Plan, tokens: Tokens) -> None:
    glass = _kconfig(plan.files["glass/color-schemes/GraphiteBlueGlass.colors"])
    solid = _kconfig(plan.files["solid/color-schemes/GraphiteBlueSolid.colors"])
    alpha = int(tokens.modes["glass"].opacity["header"] * 255 + 0.5)
    assert 0 < alpha < 255
    for scheme, expected in ((glass, alpha), (solid, 255)):
        assert scheme["Colors:Header"]["BackgroundNormal"].endswith(f",{expected}")
        assert scheme["WM"]["activeBackground"].endswith(f",{expected}")
    # Só o cabeçalho é translúcido: a área de conteúdo continua opaca no esquema.
    assert glass["Colors:View"]["BackgroundNormal"].count(",") == 2


def test_konsole_material_differs_by_mode(plan: build.Plan, tokens: Tokens) -> None:
    glass = _kconfig(plan.files["glass/konsole/GraphiteBlueGlass.colorscheme"])
    solid = _kconfig(plan.files["solid/konsole/GraphiteBlueSolid.colorscheme"])
    assert float(glass["General"]["Opacity"]) == tokens.modes["glass"].opacity["terminal"]
    assert glass["General"]["Blur"] == "true"
    assert solid["General"]["Opacity"] == "1"
    assert solid["General"]["Blur"] == "false"
    for index in range(8):
        for suffix in ("", "Faint", "Intense"):
            assert f"Color{index}{suffix}" in glass.sections()


def test_build_is_deterministic(tokens: Tokens) -> None:
    first = build.plan(tokens, SRC_DIR)
    second = build.plan(tokens, SRC_DIR)
    assert first.files == second.files
    assert first.manifest_bytes() == second.manifest_bytes()


def test_write_then_check_is_clean_and_idempotent(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    changes = build.write(plan, out, REPO_ROOT)
    assert {c.path for c in changes} == set(plan.files)
    snapshot = {p: p.stat().st_mtime_ns for p in out.rglob("*") if p.is_file()}
    assert build.diff(plan, out) == []
    assert build.write(plan, out, REPO_ROOT) == []
    assert {p: p.stat().st_mtime_ns for p in out.rglob("*") if p.is_file()} == snapshot

    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["files"]) == set(plan.files)
    assert not list(out.rglob("*.tmp")), "nenhum temporário pode sobrar"


def test_check_detects_outdated_output(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    build.write(plan, out, REPO_ROOT)
    (out / "glass/konsole/GraphiteBlueGlass.colorscheme").unlink()
    kinds = {(d.path, d.kind) for d in build.diff(plan, out)}
    assert ("glass/konsole/GraphiteBlueGlass.colorscheme", "ausente") in kinds


def test_hand_edited_output_requires_force(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    build.write(plan, out, REPO_ROOT)
    edited = out / "solid/color-schemes/GraphiteBlueSolid.colors"
    edited.write_text("editado\n", encoding="utf-8")
    with pytest.raises(MatizError, match="editados à mão"):
        build.write(plan, out, REPO_ROOT)
    assert edited.read_text(encoding="utf-8") == "editado\n", "nada pode ser sobrescrito sem --force"
    build.write(plan, out, REPO_ROOT, force=True)
    assert edited.read_bytes() == plan.files["solid/color-schemes/GraphiteBlueSolid.colors"]


def test_stale_owned_files_are_removed_but_foreign_files_kept(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    build.write(plan, out, REPO_ROOT)
    foreign = out / "glass" / "notas.txt"
    foreign.write_text("do usuário\n", encoding="utf-8")
    smaller = build.Plan({k: v for k, v in plan.files.items() if "konsole" not in k})
    changes = build.write(smaller, out, REPO_ROOT)
    assert {c.kind for c in changes} == {"obsoleto"}
    assert not (out / "glass" / "konsole").exists()
    assert foreign.read_text(encoding="utf-8") == "do usuário\n"


def test_refuses_foreign_non_empty_directory(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "importante.txt").write_text("x", encoding="utf-8")
    with pytest.raises(UnsafePathError, match="não foi criado pelo gerador"):
        build.write(plan, out, REPO_ROOT)


def test_refuses_foreign_manifest(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "manifest.json").write_text('{"generator": "outro", "files": {}}', encoding="utf-8")
    with pytest.raises(MatizError, match="não pertence"):
        build.write(plan, out, REPO_ROOT)


def test_manifest_cannot_point_outside(plan: build.Plan, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    victim = tmp_path / "victim.txt"
    victim.write_text("x", encoding="utf-8")
    manifest = {"generator": build.MANIFEST_GENERATOR, "files": {"../victim.txt": "0"}}
    (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(UnsafePathError):
        build.write(plan, out, REPO_ROOT)
    assert victim.exists()


def test_failed_plan_writes_nothing(tokens: Tokens, src_copy: Path, tmp_path: Path) -> None:
    template = src_copy / "konsole" / "scheme.colorscheme.in"
    template.write_text(template.read_text(encoding="utf-8") + "X={{ nope | rgb }}\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="token inexistente"):
        build.plan(tokens, src_copy)


def test_component_paths_are_validated(tokens: Tokens, src_copy: Path) -> None:
    (src_copy / "components.toml").write_text(
        '[[component]]\nid = "x"\ntemplate = "../escape.in"\noutput = "x"\nformat = "kconfig"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="caminho relativo inválido"):
        build.plan(tokens, src_copy)


@pytest.mark.parametrize(
    ("text", "ok"),
    [
        ("[A]\nKey=1\n", True),
        ("[Colors:Header][Inactive]\nKey=1\n", True),
        ("[A]\nKey=1\nKey=2\n", False),
        ("[A]\nKey=1\n[A]\nOther=2\n", False),
        ("[A]\nlinha solta\n", False),
        ("[Default Applications]\ninode/directory=a.desktop\nimage/svg+xml=b.desktop\n", True),
        ("[A]\nchave com espaço=1\n", False),
    ],
)
def test_kconfig_validator(text: str, ok: bool) -> None:
    assert (build.validate_kconfig(text, "t") == []) is ok


def test_preview_reflects_mode_opacity(plan: build.Plan, tokens: Tokens) -> None:
    glass = plan.files["glass/preview/GraphiteBlueGlass.svg"].decode("utf-8")
    solid = plan.files["solid/preview/GraphiteBlueSolid.svg"].decode("utf-8")
    sidebar = tokens.modes["glass"].opacity["sidebar"]
    assert f'fill-opacity="{sidebar:g}"' in glass
    assert f'fill-opacity="{sidebar:g}"' not in solid
    assert build.validate_svg(glass, "glass") == []


@pytest.mark.parametrize(
    ("svg", "message"),
    [
        ("<svg xmlns='http://www.w3.org/2000/svg'><rect", "malformado"),
        ("<html/>", "raiz deve ser <svg>"),
        ("<svg xmlns='http://www.w3.org/2000/svg'><script>x</script></svg>", "proibido"),
        ("<svg xmlns='http://www.w3.org/2000/svg'><rect onclick='x'/></svg>", "evento"),
        ("<svg xmlns='http://www.w3.org/2000/svg'><image href='http://x/y.png'/></svg>", "externa"),
        ("<svg xmlns='http://www.w3.org/2000/svg'><use href='#nope'/></svg>", "inexistente"),
        ("<svg xmlns='http://www.w3.org/2000/svg'><rect fill='url(#g)'/></svg>", "inexistente"),
        ("<svg xmlns='http://www.w3.org/2000/svg'><g id='a'/><g id='a'/></svg>", "duplicado"),
    ],
)
def test_svg_validator_rejects(svg: str, message: str) -> None:
    issues = build.validate_svg(svg, "t")
    assert any(message in issue.message for issue in issues), issues


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("f(a, [1, 2);\n", "sem abertura"),
        ("var x = { a: 1;\n", "não fechado"),
        ('print("aberto);\n', "texto não fechado"),
        ("f(); /* sem fim\n", "comentário /* não fechado"),
        ("var t = `aberto\n", "texto não fechado no fim"),
    ],
)
def test_js_validator_reports_unbalanced_scripts(text: str, message: str) -> None:
    issues = build.validate_js(text, "x.js")
    assert issues and message in issues[0].message


def test_js_validator_ignores_brackets_in_strings_and_comments() -> None:
    text = "var s = \"}) ]\";  // (\nvar t = '{';\nf({ a: [s, t] });\n"
    assert build.validate_js(text, "x.js") == []
    # Apóstrofo em comentário de bloco e chaves numa template string de várias linhas.
    text = "/* o widget d'água ( */\nvar u = `{\n  ${a}`;\nf(u);\n"
    assert build.validate_js(text, "x.js") == []
    # A linha de um erro depois de um comentário de bloco de várias linhas continua certa.
    issues = build.validate_js("/*\n\n*/\nf(];\n", "x.js")
    assert issues and issues[0].where == "x.js:4"


def _add_bundle(src: Path, files: dict[str, str], sources: str = '["extra/a", "extra/b"]') -> None:
    for relative, text in files.items():
        path = src / "extra" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    with (src / "components.toml").open("a", encoding="utf-8") as handle:
        handle.write(f'\n[[bundle]]\nid = "extra"\nsources = {sources}\noutput = "pacote/extra"\n')


def test_bundle_renders_templates_and_copies_the_rest(tokens: Tokens, src_copy: Path) -> None:
    _add_bundle(
        src_copy,
        {
            "a/ui/main.qml": "import QtQuick\nItem { }\n",
            "a/metadata.json": '{"Id": "extra"}\n',
            "b/ui/Style.qml.in": 'QtObject { property string f: "{{ typography.ui_family | text }}" }\n',
        },
    )
    files = build.plan(tokens, src_copy).files
    for mode in ("glass", "solid"):
        assert files[f"{mode}/pacote/extra/ui/main.qml"] == b"import QtQuick\nItem { }\n"
        assert files[f"{mode}/pacote/extra/metadata.json"] == b'{"Id": "extra"}\n'
        style = files[f"{mode}/pacote/extra/ui/Style.qml"].decode("utf-8")
        assert 'property string f: "Inter Variable"' in style
        assert f"{mode}/pacote/extra/ui/Style.qml.in" not in files


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"a/x.txt": "texto"}, "extensão sem validador"),
        ({"a/ui/V.qml": "Item {\n", "b/x.json": "{}"}, "não fechado"),
        ({"a/metadata.json": "{", "b/x.json": "{}"}, "JSON"),
        ({"a/main.xml": "<kcfg>", "b/x.json": "{}"}, "XML inválido"),
        ({"a/ui/V.qml": "Item { }\n", "b/ui/V.qml": "Item { }\n"}, "mais de uma pasta"),
        ({"a/ui/V.qml.in": "Item { }\n", "b/ui/V.qml": "Item { }\n"}, "mais de uma pasta"),
        ({"a/ui/V.qml.in": "Item { x: {{ nope | int }} }\n", "b/x.json": "{}"}, "token inexistente"),
    ],
)
def test_bundle_files_are_validated(tokens: Tokens, src_copy: Path, files: dict[str, str], message: str) -> None:
    _add_bundle(src_copy, files)
    (src_copy / "extra" / "b").mkdir(parents=True, exist_ok=True)
    with pytest.raises(ValidationError, match=message):
        build.plan(tokens, src_copy)


@pytest.mark.parametrize(
    ("sources", "message"),
    [
        ('["extra/a", "extra/nao-existe"]', "pasta inexistente"),
        ('["../fora"]', "caminho relativo inválido"),
        ("[]", "sources deve ser"),
        ('"extra/a"', "sources deve ser"),
    ],
)
def test_bundle_sources_are_validated(tokens: Tokens, src_copy: Path, sources: str, message: str) -> None:
    _add_bundle(src_copy, {"a/ui/V.qml": "Item { }\n"}, sources)
    with pytest.raises(ValidationError, match=message):
        build.plan(tokens, src_copy)


def test_bundle_refuses_symlinks(tokens: Tokens, src_copy: Path) -> None:
    _add_bundle(src_copy, {"a/ui/V.qml": "Item { }\n", "b/x.json": "{}"})
    (src_copy / "extra" / "a" / "ui" / "Link.qml").symlink_to(src_copy / "extra" / "a" / "ui" / "V.qml")
    with pytest.raises(ValidationError, match="link simbólico"):
        build.plan(tokens, src_copy)


def test_bundle_entries_need_exact_keys(tokens: Tokens, src_copy: Path) -> None:
    with (src_copy / "components.toml").open("a", encoding="utf-8") as handle:
        handle.write('\n[[bundle]]\nid = "x"\nsources = ["plasma"]\noutput = "x"\nformat = "qml"\n')
    with pytest.raises(ValidationError, match="exatamente de id, sources e output"):
        build.plan(tokens, src_copy)
