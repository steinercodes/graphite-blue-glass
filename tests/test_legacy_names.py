"""O que foi gravado antes do nome Matiz continua sendo reconhecido (ADR 0017).

As marcas abaixo estão copiadas, letra por letra, do que as versões de antes gravaram nas
máquinas instaladas (conferidas na máquina de referência em 2026-12-16). Não as importe do
código: o teste existe justamente para que uma mudança nelas não passe despercebida.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from matiz import build
from matiz.errors import MatizError
from matiz.tokens import Tokens
from matiz_install.installer import SERVICE_HEADER, VITRAL_SERVICE
from matiz_install.system import CONFIG, MARKER, System, config_text, theme_dirs
from tests.conftest import REPO_ROOT
from tests.test_installer import Harness
from tests.test_system import FakeSystemctl, fake_root
from tests.test_vitral_default import BEFORE, MIMEAPPS, install_app

OLD_MANIFEST_GENERATOR = "graphite-blue-glass/gbg"
OLD_SERVICE_HEADER = "# Criado por gbg-install (`vitral apply`); `vitral revert` e `uninstall` o removem.\n"
OLD_MARKER = ".graphite-blue-glass"
OLD_MARKER_TEXT = "Instalado por scripts/gbg-system (Graphite Blue Glass). Removido por `gbg-system revert`.\n"
# A tela de login de antes: o tema GraphiteBlue, que o build não tem mais (ADR 0018).
OLD_THEME_DIR, OLD_CURSOR_DIR = theme_dirs("GraphiteBlue")
NEW_THEME_DIR, NEW_CURSOR_DIR = theme_dirs("Obsidiana")
OLD_CONFIG = (
    "# Graphite Blue Glass: tela de login. Criado por scripts/gbg-system; `gbg-system revert` remove.\n"
    "[Theme]\nCurrent=GraphiteBlue\nCursorTheme=GraphiteBlue-cursors\n\n[General]\nInputMethod=\n"
)


# --- Build gerado antes da troca ------------------------------------------------------


def test_a_build_from_before_the_rename_is_still_ours(tokens: Tokens, tmp_path: Path) -> None:
    plan = build.plan(tokens, REPO_ROOT / "src")
    out = tmp_path / "out"
    build.write(plan, out, REPO_ROOT)
    manifest = out / build.MANIFEST
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["generator"] = OLD_MANIFEST_GENERATOR
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert build.read_manifest(out) == data["files"], "o instalador ainda lê o build antigo"
    build.write(plan, out, REPO_ROOT)
    assert json.loads(manifest.read_text(encoding="utf-8"))["generator"] == "matiz", "regerar grava o nome novo"


def test_other_generators_are_still_refused(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / build.MANIFEST).write_text('{"generator": "graphite-blue-glass/outro", "files": {}}', encoding="utf-8")
    with pytest.raises(MatizError, match="não pertence"):
        build.read_manifest(out)


# --- Serviço D-Bus do Vitral criado antes da troca ------------------------------------------


@pytest.fixture
def vitral_applied_before(user_env: dict[str, str], built: Path) -> Harness:
    """`vitral apply` feito pela versão de antes: o serviço com a marca antiga."""
    h = Harness(user_env, built)
    assert h.installer.install("glass") == 0
    (h.roots.config / MIMEAPPS).write_text(BEFORE, encoding="utf-8")
    install_app(h)
    assert h.installer.settings_apply("vitral") == 0
    service = h.roots.data / VITRAL_SERVICE
    service.write_text(service.read_text(encoding="utf-8").replace(SERVICE_HEADER, OLD_SERVICE_HEADER))
    assert service.read_text(encoding="utf-8").startswith(OLD_SERVICE_HEADER)
    h.out.truncate(0)
    return h


def test_reapplying_rewrites_the_old_service_with_the_new_mark(vitral_applied_before: Harness) -> None:
    h = vitral_applied_before
    assert h.installer.settings_apply("vitral") == 0
    assert (h.roots.data / VITRAL_SERVICE).read_text(encoding="utf-8").startswith(SERVICE_HEADER)


def test_revert_removes_the_old_service(vitral_applied_before: Harness) -> None:
    h = vitral_applied_before
    assert h.installer.settings_revert("vitral") == 0
    assert not (h.roots.data / VITRAL_SERVICE).exists()


def test_uninstall_removes_the_old_service(vitral_applied_before: Harness) -> None:
    h = vitral_applied_before
    assert h.installer.uninstall() == 0
    assert not (h.roots.data / VITRAL_SERVICE).exists()


def test_doctor_checks_the_old_service(vitral_applied_before: Harness) -> None:
    h = vitral_applied_before
    service = h.roots.data / VITRAL_SERVICE
    service.write_text(service.read_text(encoding="utf-8").replace("/usr/bin/vitral", "/sumiu/vitral"))
    problems = dict(h.installer._vitral_health())
    assert any("/sumiu/vitral" in text for text in problems.values()), problems


# --- Tela de login instalada antes da troca ----------------------------------------------


@pytest.fixture
def old_login(tmp_path: Path, built: Path) -> tuple[System, Path]:
    """Tema, cursores e configuração do SDDM como a versão de antes deixou."""
    root = fake_root(tmp_path)
    for folder in (OLD_THEME_DIR, OLD_CURSOR_DIR):
        (root / folder).mkdir(parents=True)
        (root / folder / OLD_MARKER).write_text(OLD_MARKER_TEXT, encoding="utf-8")
    (root / OLD_THEME_DIR / "Main.qml").write_text("// antigo\n", encoding="utf-8")
    (root / CONFIG).parent.mkdir(parents=True)
    (root / CONFIG).write_text(OLD_CONFIG, encoding="utf-8")
    fake = FakeSystemctl(root)
    return System(root, built, io.StringIO(), fake, lambda _question: True, fake.check_theme), root


def test_old_login_install_is_recognized(old_login: tuple[System, Path]) -> None:
    sut, _ = old_login
    status = sut.status_data()
    assert (status["theme"], status["cursors"], status["config"]) == (True, True, True)
    assert status["installed"] == [str(OLD_THEME_DIR), str(OLD_CURSOR_DIR)]
    assert sut.configured() == OLD_THEME_DIR, "o enable abre no greeter o tema que a configuração escolhe"


def test_installing_over_the_old_login_switches_to_the_new_theme(old_login: tuple[System, Path], built: Path) -> None:
    sut, root = old_login
    assert sut.install("glass") == 0
    theme = root / NEW_THEME_DIR
    assert (theme / MARKER).is_file()
    assert (theme / "Main.qml").read_bytes() == (built / "obsidiana/glass/sddm/Obsidiana/Main.qml").read_bytes()
    assert (root / CONFIG).read_text(encoding="utf-8") == config_text("Obsidiana")
    assert not (root / OLD_THEME_DIR).exists() and not (root / OLD_CURSOR_DIR).exists(), "as pastas antigas saem"
    assert sut.installed() == [NEW_THEME_DIR, NEW_CURSOR_DIR]


def test_revert_removes_the_old_login_install(old_login: tuple[System, Path]) -> None:
    sut, root = old_login
    assert sut.revert() == 0
    assert not (root / OLD_THEME_DIR).exists() and not (root / OLD_CURSOR_DIR).exists()
    assert not (root / CONFIG).exists()
