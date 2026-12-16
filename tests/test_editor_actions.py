"""Página Aplicar do editor: comandos, senha pelo pkexec e o fluxo plano → confirmação → instalador.

Os testes de ponta a ponta passam pela ponte do editor e pelo instalador real (`matiz_install.cli` e
`matiz_install.system`), com HOME temporário, KDE simulado e uma raiz falsa para o sistema: nada sai
da pasta do teste e nenhum pkexec de verdade roda.
"""

from __future__ import annotations

import io
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from matiz_editor import actions
from matiz_editor.app import installed_theme
from matiz_install import cli, system
from matiz_install.state import load_state
from tests.conftest import REPO_ROOT
from tests.test_installer import Harness
from tests.test_system import DISPLAY_MANAGER, FakeSystemctl, fake_root

THEMES = REPO_ROOT / "themes"
DEFAULTS = THEMES / "obsidiana" / "tokens.toml"
BUILD = Path("/caminho/do/build")


# --- Núcleo, sem interface -----------------------------------------------------------


COMMANDS = [
    (item, action)
    for item in actions.ITEMS
    for action in (actions.APPLY, actions.REVERT)
    if action == actions.APPLY or item.revert is not None  # login-theme: desfeito pelo revert do gerenciador
]


@pytest.mark.parametrize(("item", "action"), COMMANDS, ids=lambda value: getattr(value, "key", value))
@pytest.mark.parametrize("dry_run", [True, False])
def test_every_command_is_accepted_by_the_real_tools(item: actions.Item, action: str, dry_run: bool) -> None:
    """O catálogo não pode inventar opções: cada linha passa pelo parser do instalador de verdade."""
    command = actions.command_for(item.key, action, "solid", "obsidiana")
    line = actions.argv(command, REPO_ROOT, BUILD, dry_run=dry_run)
    if line[0] == actions.PKEXEC:
        line = line[1:]
    script = Path(line[0])
    assert script.is_absolute() and script.is_file(), "o pkexec exige o caminho absoluto"
    parser = cli._parser() if script.name == "matiz-install" else system.parser()
    args = parser.parse_args(line[1:])
    assert args.build == BUILD
    assert (args.dry_run, args.yes) == (dry_run, not dry_run)
    if "--mode" in command.args:
        assert args.mode == "solid"


def test_only_the_system_asks_for_the_password() -> None:
    for item in actions.ITEMS:
        command = actions.command_for(item.key, actions.APPLY, "glass", "obsidiana")
        final = actions.argv(command, REPO_ROOT, BUILD, dry_run=False)
        plan = actions.argv(command, REPO_ROOT, BUILD, dry_run=True)
        assert (final[0] == actions.PKEXEC) == (item.tool == actions.SYSTEM) == command.needs_password
        assert plan[0] != actions.PKEXEC, "o plano roda sem root"
    assert actions.status_argv(actions.SYSTEM, REPO_ROOT, BUILD)[-2:] == ["status", "--json"]


def test_unknown_actions_and_modes_are_refused() -> None:
    with pytest.raises(actions.ActionError, match="ação desconhecida"):
        actions.command_for("nada", actions.APPLY, "glass", "obsidiana")
    with pytest.raises(actions.ActionError, match="modo desconhecido"):
        actions.command_for("theme", actions.APPLY, "translucido", "obsidiana")
    with pytest.raises(actions.ActionError, match="não há como"):
        actions.command_for("login-theme", actions.REVERT, "glass", "obsidiana")


def test_outcome_explains_the_password_window() -> None:
    login = actions.command_for("login-manager", actions.APPLY, "glass", "obsidiana")
    fonts = actions.command_for("fonts", actions.APPLY, "glass", "obsidiana")
    assert actions.outcome(login, 126, "", dry_run=False) == (
        "A senha de administrador não foi confirmada. Nada foi alterado.",
        True,
    )
    text, error = actions.outcome(login, 127, "Error: No authentication agent found.", dry_run=False)
    assert error and "agente de autenticação" in text and "No authentication agent" in text
    assert actions.outcome(fonts, 126, "Erro: x", dry_run=False) == ("Erro: x", True), "126 só é senha no pkexec"
    assert actions.outcome(fonts, 0, "Plano\nConcluído: fontes aplicadas.\n", dry_run=False) == (
        "Concluído: fontes aplicadas.",
        False,
    )
    assert actions.outcome(fonts, 0, "Plano\nSimulação: nada foi alterado.\n", dry_run=True)[0].startswith("Plano")
    assert actions.outcome(fonts, 1, "", dry_run=True) == ("Aplicar: Fontes: falhou (código 1).", True)


@pytest.mark.parametrize(
    "text",
    ["", "não é json", "[]", '{"installed": "sim"}', '{"installed": true, "mode": "glass", "applied": {}}'],
)
def test_unexpected_install_status_is_an_error(text: str) -> None:
    with pytest.raises(actions.ActionError):
        actions.parse_install_status(text)


@pytest.mark.parametrize("text", ["", "{}", '{"theme": 1, "cursors": false, "config": false, "overridden": false}'])
def test_unexpected_system_status_is_an_error(text: str) -> None:
    with pytest.raises(actions.ActionError):
        actions.parse_system_status(text)


def test_run_process_joins_output_and_reports_missing_programs(tmp_path: Path) -> None:
    script = tmp_path / "fala"
    script.write_text("#!/bin/sh\necho saida\necho erro >&2\nexit 3\n", encoding="utf-8")
    script.chmod(0o755)
    assert actions.run_process([str(script)], 10) == (3, "saida\nerro\n")
    with pytest.raises(actions.ActionError, match="não encontrado"):
        actions.run_process([str(tmp_path / "nao-existe")], 10)
    slow = tmp_path / "lento"
    slow.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    slow.chmod(0o755)
    with pytest.raises(actions.ActionError, match="não terminou em 1 s"):
        actions.run_process([str(slow)], 1)


# --- Ponta a ponta, pela ponte do editor ------------------------------------------------------

pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QEventLoop  # noqa: E402

from matiz_editor import bridge as bridge_module  # noqa: E402
from matiz_editor.bridge import EditorBridge  # noqa: E402
from matiz_editor.session import Session  # noqa: E402


class Machine:
    """Faz as vezes dos scripts: o instalador real com KDE simulado e o matiz-system numa raiz falsa.

    `password` decide a janela do pkexec: True confirma, False cancela (126). Cada linha de comando
    fica registrada, para conferir o que o editor pediu.
    """

    def __init__(self, harness: Harness, root: Path) -> None:
        self.harness = harness
        self.root = root
        self.systemctl = FakeSystemctl(root)
        self.password = True
        self.calls: list[list[str]] = []

    def __call__(self, line: Sequence[str], timeout: float | None) -> tuple[int, str]:
        line = list(line)
        self.calls.append(line)
        if line[0] == actions.PKEXEC:
            if not self.password:
                return actions.PKEXEC_DISMISSED, ""
            line = line[1:]
        out = io.StringIO()
        if Path(line[0]).name == "matiz-install":
            code = cli.main(
                line[1:], out=out, err=out, stdin=io.StringIO(""), env=self.harness.env, runner=self.harness.runner
            )
            return code, out.getvalue()
        assert Path(line[0]).name == "matiz-system"
        assert line[1] == "--build"
        args = [*line[1:3], "--root", str(self.root), *line[3:]]
        code = system.main(args, out=out, run=self.systemctl, check=self.systemctl.check_theme)
        return code, out.getvalue()


@pytest.fixture
def machine(user_env: dict[str, str], built: Path, tmp_path: Path) -> Machine:
    return Machine(Harness(user_env, built), fake_root(tmp_path))


@pytest.fixture
def bridge(machine: Machine, tmp_path: Path) -> EditorBridge:
    assert QCoreApplication.instance() or QCoreApplication([])
    session = Session(THEMES, "obsidiana", tmp_path / "overrides.toml")
    return EditorBridge(session, REPO_ROOT / "src", tmp_path / "editor-build", REPO_ROOT, runner=machine)


def wait(bridge: EditorBridge, seconds: float = 120) -> None:
    deadline = time.monotonic() + seconds
    while bridge.busy:
        assert time.monotonic() < deadline, "o trabalho em segundo plano não terminou"
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        time.sleep(0.01)


def record(bridge: EditorBridge) -> tuple[list[tuple[str, bool]], list[tuple[str, str, bool]]]:
    messages: list[tuple[str, bool]] = []
    plans: list[tuple[str, str, bool]] = []
    bridge.message.connect(lambda text, error: messages.append((text, error)))
    bridge.planReady.connect(lambda title, plan, password: plans.append((title, plan, password)))
    return messages, plans


def item(bridge: EditorBridge, key: str) -> dict[str, object]:
    return next(entry for entry in bridge.items if entry["key"] == key)


def test_install_from_the_editor_shows_the_plan_then_applies(bridge: EditorBridge, machine: Machine) -> None:
    messages, plans = record(bridge)
    assert bridge.refreshStatus()
    wait(bridge)
    assert item(bridge, "theme")["applied"] is False and item(bridge, "fonts")["canApply"] is False
    assert bridge.prepare("theme", "apply", "solid")
    wait(bridge)
    assert (bridge._build_dir / "obsidiana/solid").is_dir(), "o editor gera o tema antes do plano"
    assert len(plans) == 1 and plans[0][2] is False
    assert "Instalar Obsidiana Solid" in plans[0][1] and "Simulação: nada foi alterado." in plans[0][1]
    assert load_state(machine.harness.roots) is None, "o plano não muda nada"
    assert bridge.confirm()
    wait(bridge)
    state = load_state(machine.harness.roots)
    assert state is not None and state.mode == "solid"
    assert messages[-1] == ("Konsole: o perfil vale para janelas novas.", False)
    assert item(bridge, "theme")["applied"] is True and item(bridge, "theme")["applyLabel"] == "Atualizar"
    assert bridge.installedMode == "solid" and item(bridge, "fonts")["canApply"] is True
    assert all(call[0] != actions.PKEXEC for call in machine.calls), "a pasta pessoal não pede senha"
    assert "--yes" in machine.calls[-3] and "--dry-run" in machine.calls[-4]


def test_apply_then_undo_a_part(bridge: EditorBridge, machine: Machine) -> None:
    for key, action in (("theme", "apply"), ("fonts", "apply")):
        assert bridge.prepare(key, action, "glass")
        wait(bridge)
        assert bridge.confirm()
        wait(bridge)
    assert item(bridge, "fonts")["applied"] is True and item(bridge, "fonts")["canRevert"] is True
    assert item(bridge, "fonts")["applyLabel"] == "Reaplicar"
    assert bridge.prepare("fonts", "revert", "glass")
    wait(bridge)
    assert bridge.confirm()
    wait(bridge)
    state = load_state(machine.harness.roots)
    assert state is not None and state.fonts is None
    calls = len(machine.calls)
    assert not bridge.confirm(), "um plano vale uma vez"
    assert len(machine.calls) == calls


def test_login_asks_for_the_password_and_cancel_changes_nothing(bridge: EditorBridge, machine: Machine) -> None:
    messages, plans = record(bridge)
    assert bridge.prepare("login-theme", "apply", "glass")
    wait(bridge)
    assert plans[-1][2] is True, "a janela avisa que vai pedir a senha"
    assert "/usr/share/sddm/themes/Obsidiana" in plans[-1][1]
    machine.password = False
    assert bridge.confirm()
    wait(bridge)
    assert messages[-1] == ("A senha de administrador não foi confirmada. Nada foi alterado.", True)
    assert not (machine.root / "usr/share/sddm/themes/Obsidiana").exists()
    assert machine.calls[-3][0] == actions.PKEXEC

    machine.password = True
    for key in ("login-theme", "login-manager"):
        assert bridge.prepare(key, "apply", "glass")
        wait(bridge)
        assert bridge.confirm()
        wait(bridge)
    assert (machine.root / "usr/share/sddm/themes/Obsidiana/Main.qml").is_file()
    assert (machine.root / DISPLAY_MANAGER).readlink().name == "sddm.service"
    assert item(bridge, "login-manager")["applied"] is True
    assert item(bridge, "login-manager")["canApply"] is False, "já está no SDDM"
    assert "anterior registrado: plasmalogin.service" in bridge.loginStatus

    assert bridge.prepare("login-manager", "revert", "glass")
    wait(bridge)
    assert bridge.confirm()
    wait(bridge)
    assert (machine.root / DISPLAY_MANAGER).readlink().name == "plasmalogin.service"
    assert not (machine.root / "usr/share/sddm/themes/Obsidiana").exists()


def test_unsaved_or_changed_edits_are_never_applied(bridge: EditorBridge, machine: Machine) -> None:
    messages, plans = record(bridge)
    bridge.setValue("geometry.radius_large", 14, False)
    assert not bridge.prepare("theme", "apply", "glass")
    assert messages[-1][1] and "Salve as alterações" in messages[-1][0]
    assert machine.calls == []
    assert bridge.save()
    assert bridge.prepare("theme", "apply", "glass")
    wait(bridge)
    assert plans
    bridge.setValue("geometry.radius_large", 15, False)
    assert bridge.save()
    calls = len(machine.calls)
    assert not bridge.confirm(), "o plano era de outra edição"
    assert "A edição mudou desde o plano" in messages[-1][0]
    assert len(machine.calls) == calls and load_state(machine.harness.roots) is None
    assert not bridge.confirm(), "o plano não vale duas vezes"


def test_build_is_reused_while_the_saved_edit_is_the_same(
    bridge: EditorBridge, machine: Machine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gerar leva segundos (cursores, papel de parede): só de novo quando a edição gravada muda."""
    builds: list[Path] = []
    real = bridge_module.write_build

    def counted(theme: str, tokens: Any, src: Path, out: Path, repo: Path) -> Any:
        builds.append(out)
        return real(theme, tokens, src, out, repo)

    monkeypatch.setattr(bridge_module, "write_build", counted)
    for _ in range(2):
        assert bridge.prepare("theme", "apply", "glass")
        wait(bridge)
        bridge.cancelPlan()
    assert len(builds) == 1, "mesma edição: o build não é refeito"
    style = bridge._build_dir / "obsidiana/glass/sddm/Obsidiana/Style.qml"
    before = style.read_text(encoding="utf-8")
    bridge.setValue("geometry.radius_large", 14, False)
    assert bridge.save()
    assert bridge.prepare("theme", "apply", "glass")
    wait(bridge)
    assert len(builds) == 2 and style.read_text(encoding="utf-8") != before, "edição nova, build novo"


def test_one_job_at_a_time(bridge: EditorBridge) -> None:
    assert bridge.prepare("theme", "apply", "glass")
    assert bridge.busy
    assert not bridge.prepare("fonts", "apply", "glass")
    assert not bridge.refreshStatus()
    wait(bridge)


def test_switching_themes_from_the_editor(machine: Machine, tmp_path: Path) -> None:
    """Outro tema aberto: as partes da pasta pessoal esperam a troca, que Instalar faz com o plano."""
    assert QCoreApplication.instance() or QCoreApplication([])
    assert installed_theme(machine.harness.env) is None
    session = Session(THEMES, "obsidiana", tmp_path / "obsidiana.toml")
    bridge = EditorBridge(
        session,
        REPO_ROOT / "src",
        tmp_path / "editor-build",
        REPO_ROOT,
        runner=machine,
        overrides_for=lambda theme: tmp_path / f"{theme}.toml",
    )
    messages, plans = record(bridge)
    assert bridge.prepare("theme", "apply", "glass")
    wait(bridge)
    assert bridge.confirm()
    wait(bridge)
    assert installed_theme(machine.harness.env) == "obsidiana", "o editor abre no tema instalado"
    assert bridge.installedTheme == "obsidiana" and item(bridge, "fonts")["canApply"] is True
    assert bridge.prepare("login-theme", "apply", "glass")
    wait(bridge)
    assert bridge.confirm()
    wait(bridge)
    assert item(bridge, "theme")["applyLabel"] == item(bridge, "login-theme")["applyLabel"] == "Atualizar"

    assert bridge.selectTheme("brasa")
    assert item(bridge, "fonts")["canApply"] is False, "o build do Brasa não é o instalado"
    assert item(bridge, "theme")["canApply"] is True
    assert item(bridge, "theme")["applyLabel"] == item(bridge, "login-theme")["applyLabel"] == "Trocar"
    assert bridge.prepare("theme", "apply", "glass")
    wait(bridge)
    # O build do editor só tem o tema em edição: o instalado aparece pela pasta (`_theme_name`).
    assert "Trocar o tema obsidiana por Brasa Glass" in plans[-1][1]
    assert (bridge._build_dir / "brasa/theme.json").is_file()
    assert bridge.confirm()
    wait(bridge)
    assert messages[-1][1] is False, messages[-1]
    assert installed_theme(machine.harness.env) == "brasa"
    assert bridge.installedTheme == "brasa" and item(bridge, "fonts")["canApply"] is True
    assert machine.harness.runner.value("kdeglobals", "General", "ColorScheme") == "BrasaGlass"
    assert item(bridge, "theme")["applyLabel"] == "Atualizar"

    assert bridge.prepare("login-theme", "apply", "glass")
    wait(bridge)
    assert "Instalar a tela de login Brasa" in plans[-1][1]
    assert "remover /usr/share/sddm/themes/Obsidiana (de outro tema)" in plans[-1][1]
    assert bridge.confirm()
    wait(bridge)
    assert (machine.root / "usr/share/sddm/themes/Brasa/Main.qml").is_file()
    assert not (machine.root / "usr/share/sddm/themes/Obsidiana").exists()
    assert item(bridge, "login-theme")["applyLabel"] == "Atualizar"
