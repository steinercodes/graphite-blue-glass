"""Tradução conforme o idioma do sistema (ADR 0019): escolha do idioma, catálogos, extração e geração."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from matiz import i18n
from matiz.build import _strings_files, validate_js, validate_json
from matiz.errors import ValidationError
from matiz.render import render

REPO = Path(__file__).resolve().parents[1]
QML_RUNTIME = Path("/usr/lib/qt6/bin/qml")


# --- Escolha do idioma ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("candidates", "chosen"),
    [
        (["pt_BR.UTF-8"], "pt"),
        (["pt-BR", "pt"], "pt"),
        (["de_DE@euro"], "de"),
        (["es-MX"], "es"),
        (["IT"], "it"),
        (["en_GB.UTF-8"], "en"),
        (["fr_FR.UTF-8"], "en"),
        (["fr", "it"], "it"),
        (["C"], "en"),
        ([], "en"),
    ],
)
def test_choose_takes_the_first_supported_language_or_english(candidates: list[str], chosen: str) -> None:
    assert i18n.choose(candidates) == chosen


@pytest.mark.parametrize(
    ("env", "chosen"),
    [
        ({"LANG": "pt_BR.UTF-8"}, "pt"),
        ({"LANG": "pt_BR.UTF-8", "LANGUAGE": "de:en"}, "de"),
        ({"LANG": "pt_BR.UTF-8", "LANGUAGE": "fr:es"}, "es"),
        ({"LANG": "C", "LANGUAGE": "it"}, "it"),  # como o Qt: LANGUAGE vale também com a localidade C
        ({"LANG": "en_US.UTF-8", "LC_MESSAGES": "es_ES.UTF-8"}, "es"),
        ({"LANG": "de_DE.UTF-8", "LC_ALL": "it_IT.UTF-8", "LC_MESSAGES": "es_ES.UTF-8"}, "it"),
        ({"LANG": "fr_FR.UTF-8"}, "en"),
        ({"LANG": "C"}, "en"),
        ({}, "en"),
    ],
)
def test_language_follows_the_environment_like_qt(env: dict[str, str], chosen: str) -> None:
    assert i18n.language(env) == chosen


# --- Catálogos ----------------------------------------------------------------------


def test_parse_po_reads_entries_continuations_and_escapes() -> None:
    text = (
        '# comentário\nmsgid ""\nmsgstr ""\n"Language: de\\n"\n\n'
        '#: x.py:1\nmsgid "Abrir {name}"\nmsgstr "{name} öffnen"\n\n'
        'msgid "Duas "\n"linhas"\nmsgstr "Zwei "\n"Zeilen \\"x\\"\\n"\n\n'
        'msgid "Sem tradução"\nmsgstr ""\n'
    )
    assert i18n.parse_po(text, "de.po") == {
        "Abrir {name}": "{name} öffnen",
        "Duas linhas": 'Zwei Zeilen "x"\n',
        "Sem tradução": "",
    }


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ('#, fuzzy\nmsgid "a"\nmsgstr "b"\n', "fuzzy"),
        ('msgctxt "c"\nmsgid "a"\nmsgstr "b"\n', "msgctxt"),
        ('msgid "a"\nmsgid_plural "as"\nmsgstr[0] "b"\n', "msgid_plural"),
        ('msgid "a"\nmsgstr "b"\n\nmsgid "a"\nmsgstr "c"\n', "repetido"),
        ('msgid "a"\n\n', "sem msgid ou msgstr"),
        ('msgid "a"\nmsgstr b\n', "aspas"),
        ('msgid "a"\nmsgstr "b"\nlixo\n', "não reconhecida"),
    ],
)
def test_parse_po_refuses_what_matiz_does_not_use(text: str, problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        i18n.parse_po(text, "x.po")


def test_po_text_round_trips() -> None:
    entries = {"Olá, {name}": "Hello, {name}", 'Aspas "e" barra \\': 'Quotes "and" backslash \\', "Ç\n": "C\n"}
    text = i18n.po_text(entries, "en", {"Olá, {name}": ["a.py:1"]})
    assert i18n.parse_po(text, "en.po") == entries
    assert "#: a.py\n" in text and "a.py:1" not in text


@pytest.mark.parametrize(
    ("original", "translation", "same"),
    [
        ("Copiar {count} de {total}", "Copy {count} of {total}", True),
        ("Copiar {count} de {total}", "{total}: {count} copied", True),
        ("Copiar {count}", "Copy {amount}", False),
        ("Copiar {count}", "Copy", False),
        ("Abrir %1 em %2", "Open %1 in %2", True),
        ("Abrir %1 em %2", "Open %1", False),
        ("Valor {ratio:.2f}", "Value {ratio:.2f}", True),
        ("Texto", "Text {", False),
        ("Texto", "Text {{literal}}", True),
    ],
)
def test_placeholders_compare_markers_and_stray_braces(original: str, translation: str, same: bool) -> None:
    assert (i18n.placeholders(original) == i18n.placeholders(translation)) is same


# --- Extração ------------------------------------------------------------------------


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def fake_repo(tmp_path: Path) -> Path:
    _write(
        tmp_path / "scripts/matiz_install/x.py",
        'from matiz.i18n import _, N_\nTITLE = N_("Título")\nprint(_("Olá, {name}").format(name="a"), _(TITLE))\n',
    )
    _write(
        tmp_path / "src/plasma/plasmoids/a/contents/ui/main.qml",
        'import "Strings.js" as S\nText { text: S.t("Rede") }\n',
    )
    _write(tmp_path / "vitral/qml/Main.qml", 'Text { text: i18n.t("Abrir %1").arg(x) }\n')
    _write(tmp_path / "vitral/src/a.cpp", 'auto x = T("Copiar %1").arg(n); auto y = QStringLiteral("id");\n')
    _write(
        tmp_path / "src/plasma/plasmoids/a/metadata.json",
        '{\n    "KPlugin": {\n        "Authors": [\n            {\n                "Name": "Fulano"\n            }\n'
        '        ],\n        "Name": "Matiz: Rede",\n        "Description": "Tráfego da rede"\n    }\n}\n',
    )
    _write(
        tmp_path / "src/sddm/metadata.desktop.in",
        "[X]\nName={{ meta.name | text }}\nDescription=Tela do {{ meta.name | text }}\n",
    )
    _write(
        tmp_path / "themes/t/tokens.toml",
        '[layout.topbar]\nlauncher_label = "Aplicativos"\n\n[[contrast]]\nlabel = "texto na janela"\n',
    )
    return tmp_path


def test_extract_finds_every_kind_of_marker(fake_repo: Path) -> None:
    found = i18n.extract(fake_repo)
    assert set(found) == {
        "Título",
        "Olá, {name}",
        "Rede",
        "Abrir %1",
        "Copiar %1",
        "Matiz: Rede",
        "Tráfego da rede",
        "Tela do %1",
        "Aplicativos",
        "texto na janela",
    }
    assert found["Olá, {name}"] == ["scripts/matiz_install/x.py:3"]
    assert "Fulano" not in found  # autores não são traduzidos


@pytest.mark.parametrize(
    ("relative", "text", "problem"),
    [
        ("scripts/matiz_install/x.py", 'from matiz.i18n import _\n_(f"a {b}")\n', "texto literal"),
        ("scripts/matiz_install/x.py", 'from matiz.i18n import _\n_("a" + b)\n', "texto literal"),
        ("scripts/matiz_install/x.py", "from matiz.i18n import N_\nN_(name)\n", "texto literal"),
        ("scripts/matiz_install/x.py", 'from matiz.i18n import _\n_("a", "b")\n', "só o texto"),
        ("vitral/qml/A.qml", 'Text { text: i18n.t("Abrir " + nome) }\n', "concatenado"),
        ("vitral/src/a.cpp", 'auto x = T("Copiar " + n);\n', "concatenado"),
    ],
)
def test_extract_refuses_markers_that_cannot_be_translated(
    tmp_path: Path, relative: str, text: str, problem: str
) -> None:
    _write(tmp_path / relative, text)
    with pytest.raises(ValidationError, match=problem):
        i18n.extract(tmp_path)


def test_update_fill_and_check(fake_repo: Path) -> None:
    catalogs = fake_repo / "i18n"
    assert i18n.update(fake_repo, catalogs) == dict.fromkeys(i18n.TRANSLATED, 10)
    problems = i18n.check(fake_repo, catalogs)
    assert len(problems) == 40 and all("sem tradução" in str(p) for p in problems)

    translations = {msgid: f"[{msgid}]" for msgid in i18n.extract(fake_repo)}
    for code in i18n.TRANSLATED:
        assert i18n.fill(code, translations, fake_repo, catalogs) == 10
    assert i18n.check(fake_repo, catalogs) == []

    i18n.fill("de", {"Olá, {name}": "Hallo, {nome}"}, fake_repo, catalogs)
    assert [p.message for p in i18n.check(fake_repo, catalogs)] == [
        "marcadores diferentes em 'Hallo, {nome}' (original: 'Olá, {name}')"
    ]
    with pytest.raises(ValidationError, match="não usa"):
        i18n.fill("de", {"Inexistente": "x"}, fake_repo, catalogs)
    with pytest.raises(ValidationError, match="idioma fora"):
        i18n.fill("fr", {}, fake_repo, catalogs)

    # Um texto que sai do código sai do catálogo no update, e o check acusa o que sobrou antes dele.
    (fake_repo / "vitral/src/a.cpp").write_text("auto y = 1;\n", encoding="utf-8")
    assert any("não aparece mais" in p.message for p in i18n.check(fake_repo, catalogs))
    i18n.update(fake_repo, catalogs)
    assert "Copiar %1" not in i18n.read_po(catalogs / "de.po")
    assert i18n.read_po(catalogs / "de.po")["Rede"] == "[Rede]"


def test_repository_catalogs_are_complete() -> None:
    """Todo texto marcado no repositório tem tradução em todos os idiomas (o mesmo que `make i18n-check`)."""
    assert [str(issue) for issue in i18n.check()] == []


# --- Tempo de execução ------------------------------------------------------------------


def test_translate_uses_the_catalog_and_keeps_the_original_without_one(tmp_path: Path) -> None:
    (tmp_path / "de.po").write_text(i18n.po_text({"Rede": "Netzwerk", "Vazio": ""}, "de", {}), encoding="utf-8")
    assert i18n.translate("Rede", "de", tmp_path) == "Netzwerk"
    assert i18n.translate("Vazio", "de", tmp_path) == "Vazio"
    assert i18n.translate("Outro", "de", tmp_path) == "Outro"
    assert i18n.translate("Rede", "pt", tmp_path) == "Rede"


def test_unreadable_catalog_warns_once_and_keeps_portuguese(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "it.po").write_text('msgid "Rede"\nmsgstr quebrado\n', encoding="utf-8")
    assert i18n.translate("Rede", "it", tmp_path) == "Rede"
    assert i18n.translate("Rede", "it", tmp_path) == "Rede"
    warnings = capsys.readouterr().err.splitlines()
    assert len(warnings) == 1 and "ilegível" in warnings[0] and "it.po" in warnings[0]


def test_unreadable_catalog_of_the_system_language_does_not_recurse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """O erro de leitura do catálogo traduz a própria mensagem (ValidationError): não pode reler o catálogo."""
    (tmp_path / "it.po").write_text('msgid "Rede"\nmsgstr quebrado\n', encoding="utf-8")
    monkeypatch.setattr(i18n, "CATALOG_DIR", tmp_path)
    monkeypatch.setenv("LANGUAGE", "it")
    assert i18n._("Rede") == "Rede"
    assert "ilegível" in capsys.readouterr().err


def test_python_marker_follows_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    text = next(msgid for msgid in i18n.extract() if msgid == "Rede")
    monkeypatch.setenv("LANGUAGE", "de")
    assert i18n._(text) == i18n.load_catalog("de")[text]
    monkeypatch.setenv("LANGUAGE", "fr")
    monkeypatch.setenv("LANG", "fr_FR.UTF-8")  # LANG também entra na lista, depois de LANGUAGE
    assert i18n._(text) == i18n.load_catalog("en")[text]
    monkeypatch.setenv("LANGUAGE", "pt_BR")
    assert i18n._(text) == text


# --- Arquivos gerados ---------------------------------------------------------------------

CATALOGS = {"en": {"Rede": "Network", "Tela do %1": "%1 screen"}, "es": {}, "it": {}, "de": {"Rede": "Netzwerk"}}


def test_localize_metadata_json_keeps_authors_and_adds_languages() -> None:
    template = (
        '{\n    "KPlugin": {\n        "Authors": [{"Name": "Matiz"}],\n'
        '        "Name": "Rede",\n        "Description": "Tela do {{ meta.name | text }}"\n    }\n}\n'
    )
    rendered = template.replace("{{ meta.name | text }}", 'Ob"sidiana')
    text = i18n.localize_metadata(template, rendered, "json", i18n.lookup(CATALOGS), lambda _m: 'Ob"sidiana')
    plugin = json.loads(text)["KPlugin"]
    assert plugin["Authors"] == [{"Name": "Matiz"}]
    assert plugin["Name"] == "Network" and plugin["Name[pt]"] == "Rede" and plugin["Name[de]"] == "Netzwerk"
    assert plugin["Name[es]"] == "Rede"  # sem tradução, o original
    assert plugin["Description"] == 'Ob"sidiana screen' and plugin["Description[pt]"] == 'Tela do Ob"sidiana'
    assert validate_json(text, "metadata.json") == []


def test_localize_metadata_desktop_skips_values_without_words() -> None:
    template = "[SddmGreeterTheme]\nName={{ meta.name | text }}\nDescription=Tela do {{ meta.name | text }}\n"
    rendered = template.replace("{{ meta.name | text }}", "Obsidiana")
    text = i18n.localize_metadata(template, rendered, "desktop", i18n.lookup(CATALOGS), lambda _m: "Obsidiana")
    assert text.splitlines() == [
        "[SddmGreeterTheme]",
        "Name=Obsidiana",
        "Description[pt]=Tela do Obsidiana",
        "Description[es]=Tela do Obsidiana",
        "Description[it]=Tela do Obsidiana",
        "Description[de]=Tela do Obsidiana",
        "Description=Obsidiana screen",
    ]


def test_translations_filter_gives_every_language() -> None:
    label = next(iter(i18n.extract()))
    rendered = render("x = {{ label | translations }};\n", {"label": label}, "t.js")
    data = json.loads(rendered.removeprefix("x = ").rstrip(";\n"))
    assert set(data) == set(i18n.LANGUAGES) and data["pt"] == label
    custom = json.loads(render("{{ label | translations }}", {"label": "Meu rótulo"}, "t.js"))
    assert set(custom.values()) == {"Meu rótulo"}  # rótulo trocado pelo usuário: igual em todos


def test_strings_files_are_generated_per_folder_and_checked() -> None:
    files = {
        "glass/a/contents/ui/main.qml": b'import "Strings.js" as S\nText { text: S.t("Rede") }\n',
        "glass/a/contents/ui/Other.qml": b'Text { text: S.t("Tela do %1").arg(x) }\n',
        "glass/b/Main.qml": b"Text { text: 1 }\n",
        "solid/a/contents/ui/main.qml": b'import "Strings.js" as S\n',
    }
    result, issues = _strings_files(files, "glass", CATALOGS)
    assert list(result) == ["glass/a/contents/ui/Strings.js"]
    assert [issue.message for issue in issues] == ['usa S.t(...) sem import "Strings.js" as S']
    script = result["glass/a/contents/ui/Strings.js"].decode()
    assert validate_js(script, "Strings.js") == []
    assert '"Rede": "Netzwerk"' in script and '"Tela do %1": "%1 screen"' in script

    _result, issues = _strings_files({"glass/a/Strings.js": b"var x;\n"}, "glass", CATALOGS)
    assert [issue.message for issue in issues] == ["Strings.js é gerado dos catálogos; não o escreva em src/"]


@pytest.mark.skipif(not QML_RUNTIME.is_file(), reason="sem o qml do Qt 6 (qt6-declarative)")
@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"LANG": "pt_BR.UTF-8"}, "Rede|Tela do X"),
        ({"LANG": "pt_BR.UTF-8", "LANGUAGE": "de:en"}, "Netzwerk|Tela do X"),
        ({"LANG": "en_US.UTF-8"}, "Network|X screen"),
        ({"LANG": "fr_FR.UTF-8"}, "Network|X screen"),
        ({"LANG": "C"}, "Network|X screen"),
    ],
)
def test_strings_js_picks_the_language_in_qml(tmp_path: Path, env: dict[str, str], expected: str) -> None:
    """O Strings.js gerado, carregado pelo QML do Qt, escolhe o idioma como o Python."""
    (tmp_path / "Strings.js").write_text(i18n.strings_js(["Rede", "Tela do %1"], CATALOGS), encoding="utf-8")
    (tmp_path / "t.qml").write_text(
        'import QtQuick\nimport "Strings.js" as S\n'
        'Item { Component.onCompleted: { console.log("R=" + S.t("Rede") + "|" + S.t("Tela do %1").arg("X")); '
        "Qt.quit() } }\n",
        encoding="utf-8",
    )
    base = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
        "QT_LOGGING_RULES": "qml.debug=true;js.debug=true",
    }
    result = subprocess.run(
        [str(QML_RUNTIME), str(tmp_path / "t.qml")], env=base | env, capture_output=True, text=True, timeout=60
    )
    lines = [line for line in (result.stdout + result.stderr).splitlines() if "R=" in line]
    assert result.returncode == 0 and len(lines) == 1, result.stderr
    assert lines[0].split("R=", 1)[1] == expected
    assert i18n.language(env) == {"Rede": "pt", "Netzwerk": "de"}.get(expected.split("|")[0], "en")


def test_catalogs_are_valid_for_msgfmt() -> None:
    """Os catálogos também são .po válidos para o gettext (msgfmt), se ele estiver instalado."""
    msgfmt = shutil.which("msgfmt")
    if msgfmt is None:
        pytest.skip("sem o msgfmt (gettext)")
    for code in i18n.TRANSLATED:
        result = subprocess.run(
            [msgfmt, "--check-format", "-o", "/dev/null", str(i18n.CATALOG_DIR / f"{code}.po")],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr


def test_state_status_is_translated_only_for_display(monkeypatch: pytest.MonkeyPatch) -> None:
    """O valor gravado no registro é um código; `status` e `doctor` mostram a tradução."""
    from matiz_install.installer import _status_label
    from matiz_install.state import IN_PROGRESS, INSTALLED

    assert (_status_label(INSTALLED), _status_label(IN_PROGRESS)) == ("instalado", "em andamento")
    monkeypatch.setenv("LANGUAGE", "de")
    assert _status_label(INSTALLED) == i18n.load_catalog("de")["instalado"]
    assert _status_label("outro-valor") == "outro-valor"


@pytest.mark.parametrize("language", ["en_US.UTF-8", "fr_FR.UTF-8"])
def test_installer_help_follows_the_system_language(language: str) -> None:
    """De ponta a ponta: o instalador em inglês, também num idioma sem tradução (francês)."""
    env = {"PATH": "/usr/bin:/bin", "LANG": language}
    result = subprocess.run(
        [str(REPO / "scripts/matiz-install"), "--help"], env=env, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    english = i18n.load_catalog("en")
    portuguese_only = [msgid for msgid in english if msgid in result.stdout and english[msgid] not in result.stdout]
    assert portuguese_only == []
    assert any(english[msgid] in result.stdout for msgid in english if len(english[msgid]) > 20)
