"""`vitral apply`/`revert`: Vitral como gerenciador de arquivos padrão, com o KDE simulado."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from matiz_install import cli
from matiz_install.errors import InstallError
from matiz_install.installer import SERVICE_HEADER, VITRAL_DESKTOP, VITRAL_SERVICE
from matiz_install.state import load_state, save_state
from tests.fakes import META_E, read_ini
from tests.test_installer import Harness

MIMEAPPS = "mimeapps.list"
DEFAULTS = "Default Applications"
# Associações do usuário antes do `vitral apply`: o Dolphin para pastas e outras alheias.
BEFORE = (
    "[Added Associations]\ntext/plain=org.kde.kate.desktop;\n\n"
    "[Default Applications]\ninode/directory=org.kde.dolphin.desktop\ntext/plain=org.kde.kate.desktop\n"
)
REPO_DESKTOP = Path(__file__).resolve().parents[1] / "vitral" / VITRAL_DESKTOP
DOLPHIN_SHORTCUT = "kglobalaccel/org.kde.dolphin.desktop/_launch"
VITRAL_SHORTCUT = f"kglobalaccel/{VITRAL_DESKTOP}/_launch"
RELOAD = ["--dest=org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.ReloadConfig"]


def mimeapps(h: Harness) -> dict[str, dict[str, str]]:
    path = h.roots.config / MIMEAPPS
    return read_ini(path) if path.exists() else {}


def install_app(h: Harness) -> None:
    """O que `make vitral-install` deixa: o programa no PATH e o .desktop em ~/.local/share/applications."""
    h.runner.tools.add("vitral")
    applications = h.roots.data / "applications"
    applications.mkdir(parents=True, exist_ok=True)
    (applications / VITRAL_DESKTOP).write_bytes(REPO_DESKTOP.read_bytes())


@pytest.fixture
def installed(user_env: dict[str, str], built: Path) -> Harness:
    h = Harness(user_env, built)
    assert h.installer.install("glass") == 0
    (h.roots.config / MIMEAPPS).write_text(BEFORE, encoding="utf-8")
    install_app(h)
    h.out.truncate(0)
    return h


def test_apply_makes_vitral_the_default_and_creates_the_dbus_service(installed: Harness) -> None:
    h = installed
    assert not (h.roots.data / "dbus-1").exists()
    assert h.installer.settings_apply("vitral") == 0
    assert mimeapps(h)[DEFAULTS] == {"inode/directory": VITRAL_DESKTOP, "text/plain": "org.kde.kate.desktop"}
    assert mimeapps(h)["Added Associations"] == {"text/plain": "org.kde.kate.desktop;"}
    service = (h.roots.data / VITRAL_SERVICE).read_text(encoding="utf-8")
    assert service == (
        f"{SERVICE_HEADER}[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/usr/bin/vitral --daemon\n"
    )
    state = load_state(h.roots)
    assert state is not None
    assert state.vitral == {
        f"{MIMEAPPS}/{DEFAULTS}/inode/directory": "org.kde.dolphin.desktop",
        VITRAL_SHORTCUT: "[]",
        DOLPHIN_SHORTCUT: json.dumps([META_E]),
    }
    assert {"dbus-1", "dbus-1/services"} <= set(state.created_dirs)
    assert "mimeapps.list [Default Applications] inode/directory = org.graphiteblue.vitral.desktop" in h.out.getvalue()


def test_revert_restores_the_previous_manager_and_removes_the_service(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("vitral")
    h.installer.settings_apply("vitral")  # a segunda vez não troca o ponto de retorno
    h.out.truncate(0)
    assert h.installer.settings_revert("vitral") == 0
    assert f"remover ~/.local/share/{VITRAL_SERVICE}" in h.out.getvalue()
    assert mimeapps(h)[DEFAULTS] == {"inode/directory": "org.kde.dolphin.desktop", "text/plain": "org.kde.kate.desktop"}
    assert not (h.roots.data / "dbus-1").exists(), "as pastas criadas pelo apply saem vazias"
    assert h.runner.shortcuts == {"org.kde.dolphin.desktop": [META_E], VITRAL_DESKTOP: []}
    state = load_state(h.roots)
    assert state is not None and state.vitral is None
    assert not {"dbus-1", "dbus-1/services"} & set(state.created_dirs)
    with pytest.raises(InstallError, match="nada a desfazer"):
        h.installer.settings_revert("vitral")


def test_revert_keeps_service_folders_that_already_existed(installed: Harness) -> None:
    h = installed
    other = h.roots.data / "dbus-1/services/org.example.Outro.service"
    other.parent.mkdir(parents=True)
    other.write_text("[D-BUS Service]\nName=org.example.Outro\nExec=/usr/bin/outro\n", encoding="utf-8")
    h.installer.settings_apply("vitral")
    state = load_state(h.roots)
    assert state is not None and not {"dbus-1", "dbus-1/services"} & set(state.created_dirs)
    h.installer.settings_revert("vitral")
    assert not (h.roots.data / VITRAL_SERVICE).exists()
    assert other.is_file()


def test_without_a_previous_default_revert_removes_the_key(installed: Harness) -> None:
    h = installed
    (h.roots.config / MIMEAPPS).unlink()
    h.installer.settings_apply("vitral")
    h.installer.settings_revert("vitral")
    assert "inode/directory" not in mimeapps(h).get(DEFAULTS, {})


@pytest.mark.parametrize(
    ("missing", "message"),
    [
        ("program", r"precisa de vitral \(o próprio Vitral\)"),
        ("desktop", r"org\.graphiteblue\.vitral\.desktop não está em nenhuma pasta applications"),
        ("component", r"precisa dos componentes vitral"),
    ],
)
def test_refused_without_the_installed_app(user_env: dict[str, str], built: Path, missing: str, message: str) -> None:
    h = Harness(user_env, built)
    components = ["color-scheme", "plasma-theme"] if missing == "component" else None
    assert h.installer.install("glass", components) == 0
    install_app(h)
    if missing == "program":
        h.runner.tools.discard("vitral")
    if missing == "desktop":
        (h.roots.data / "applications" / VITRAL_DESKTOP).unlink()
    before = h.home()
    with pytest.raises(InstallError, match=message):
        h.installer.settings_apply("vitral")
    assert h.home() == before


def test_desktop_file_is_found_in_the_system_data_dirs(installed: Harness, tmp_path: Path) -> None:
    h = installed
    (h.roots.data / "applications" / VITRAL_DESKTOP).unlink()
    system = tmp_path / "usr-share"
    (system / "applications").mkdir(parents=True)
    (system / "applications" / VITRAL_DESKTOP).write_bytes(REPO_DESKTOP.read_bytes())
    h.env["XDG_DATA_DIRS"] = f"{tmp_path / 'vazio'}:{system}"
    assert h.installer.settings_apply("vitral") == 0


def test_a_foreign_service_file_is_never_replaced(installed: Harness) -> None:
    h = installed
    target = h.roots.data / VITRAL_SERVICE
    target.parent.mkdir(parents=True)
    target.write_text("[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/opt/outro\n", encoding="utf-8")
    before = h.home()
    with pytest.raises(InstallError, match="não foi criado por este instalador"):
        h.installer.settings_apply("vitral")
    assert h.home() == before


def test_an_unsafe_program_path_is_refused(installed: Harness) -> None:
    h = installed
    h.runner.which = lambda name: "/home/x/meus programas/vitral" if name == "vitral" else f"/usr/bin/{name}"  # type: ignore[method-assign]
    with pytest.raises(InstallError, match="inaceitável num serviço D-Bus"):
        h.installer.settings_apply("vitral")
    assert not (h.roots.data / VITRAL_SERVICE).exists()


def test_uninstall_reverts_the_default_and_removes_the_service(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("vitral")
    assert h.installer.install("solid") == 0
    state = load_state(h.roots)
    assert state is not None and state.vitral is not None, "reinstalar mantém o ponto de retorno"
    assert h.installer.uninstall() == 0
    assert mimeapps(h)[DEFAULTS]["inode/directory"] == "org.kde.dolphin.desktop"
    assert not (h.roots.data / "dbus-1").exists()


def test_dry_run_and_cancel_change_nothing(installed: Harness) -> None:
    h = installed
    before = h.home()
    assert h.installer.settings_apply("vitral", dry_run=True) == 0
    assert "org.freedesktop.FileManager1" in h.out.getvalue()
    h.answers = [False]
    assert h.installer.settings_apply("vitral") == 1
    assert h.home() == before


def test_cli_vitral_commands(installed: Harness) -> None:
    h = installed
    out, err = io.StringIO(), io.StringIO()

    def run(*args: str) -> int:
        return cli.main(
            ["--build", str(h.build_dir), *args], out=out, err=err, stdin=io.StringIO(), env=h.env, runner=h.runner
        )

    assert run("vitral", "apply", "--yes") == 0, err.getvalue()
    assert run("status") == 0
    assert "Gerenciador de arquivos: Vitral" in out.getvalue()
    assert run("vitral", "revert", "--yes") == 0, err.getvalue()
    assert mimeapps(h)[DEFAULTS]["inode/directory"] == "org.kde.dolphin.desktop"


def test_apply_and_revert_make_the_session_bus_reread_the_services(installed: Harness) -> None:
    """Uma pasta de serviços criada depois do início da sessão não é observada pelo dbus-broker."""
    h = installed
    h.installer.settings_apply("vitral")
    assert h.runner.signals.count(RELOAD) == 1
    write = next(i for i, c in enumerate(h.runner.calls) if c[0] == "kwriteconfig6")
    reload = next(i for i, c in enumerate(h.runner.calls) if c[0] == "dbus-send")
    assert write < reload
    h.installer.settings_revert("vitral")
    assert h.runner.signals.count(RELOAD) == 2


def test_without_dbus_send_the_service_waits_for_the_next_session(installed: Harness) -> None:
    h = installed
    h.runner.tools.discard("dbus-send")
    assert h.installer.settings_apply("vitral") == 0
    assert (h.roots.data / VITRAL_SERVICE).is_file()
    assert "vale a partir da próxima sessão" in h.out.getvalue()


def test_apply_moves_meta_e_from_dolphin_to_vitral_and_revert_gives_it_back(installed: Harness) -> None:
    h = installed
    assert h.installer.settings_apply("vitral") == 0
    assert "atalho global Meta+E: inicia org.graphiteblue.vitral.desktop em vez de org.kde.dolphin.desktop" in (
        h.out.getvalue()
    )
    assert h.runner.shortcuts == {"org.kde.dolphin.desktop": [], VITRAL_DESKTOP: [META_E]}
    h.out.truncate(0)
    assert h.installer.settings_revert("vitral") == 0
    assert f"{DOLPHIN_SHORTCUT}: Meta+E" in h.out.getvalue()
    assert f"{VITRAL_SHORTCUT}: nenhum atalho" in h.out.getvalue()
    assert h.runner.shortcuts == {"org.kde.dolphin.desktop": [META_E], VITRAL_DESKTOP: []}


def test_other_dolphin_shortcuts_stay_with_dolphin(installed: Harness) -> None:
    h = installed
    extra = [0x10000000 | 0x04000000 | 0x46, 0, 0, 0]  # Meta+Alt+F
    h.runner.shortcuts["org.kde.dolphin.desktop"] = [META_E, extra]
    h.installer.settings_apply("vitral")
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == [extra]
    h.installer.settings_revert("vitral")
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == [META_E, extra]


def test_a_record_from_before_the_shortcut_gets_its_return_point(installed: Harness) -> None:
    """Quem rodou `vitral apply` antes desta versão: o segundo apply guarda e move o atalho."""
    h = installed
    h.runner.tools.discard("busctl")
    h.installer.settings_apply("vitral")
    assert "Sem o busctl, o atalho Meta+E ficou como estava." in h.out.getvalue()
    assert h.runner.shortcuts == {"org.kde.dolphin.desktop": [META_E]}
    state = load_state(h.roots)
    assert state is not None and state.vitral is not None and DOLPHIN_SHORTCUT not in state.vitral
    h.runner.tools.add("busctl")
    h.installer.settings_apply("vitral")
    assert h.runner.shortcuts == {"org.kde.dolphin.desktop": [], VITRAL_DESKTOP: [META_E]}
    h.installer.settings_revert("vitral")
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == [META_E]


def test_meta_e_taken_by_another_app_is_reported_and_reverted_cleanly(installed: Harness) -> None:
    h = installed
    h.runner.shortcuts = {"org.kde.dolphin.desktop": [], "org.kde.kate.desktop": [list(META_E)]}
    with pytest.raises(InstallError, match="não aceitou Meta\\+E"):
        h.installer.settings_apply("vitral")
    assert h.installer.settings_revert("vitral") == 0
    assert h.runner.shortcuts["org.kde.kate.desktop"] == [META_E]
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == []
    assert h.runner.shortcuts[VITRAL_DESKTOP] == []


def test_a_corrupted_shortcut_record_is_refused_before_any_change(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("vitral")
    state = load_state(h.roots)
    assert state is not None and state.vitral is not None
    state.vitral[DOLPHIN_SHORTCUT] = "[[1, 2]]"
    save_state(h.roots, state)
    before = (h.roots.config / MIMEAPPS).read_text(encoding="utf-8")
    with pytest.raises(InstallError, match="atalho inválido"):
        h.installer.settings_revert("vitral")
    assert (h.roots.config / MIMEAPPS).read_text(encoding="utf-8") == before
    assert h.runner.shortcuts[VITRAL_DESKTOP] == [META_E]


def test_uninstall_validates_every_record_before_changing_anything(installed: Harness) -> None:
    """Um registro de atalho corrompido recusa o uninstall inteiro, antes de desfazer outros conjuntos."""
    h = installed
    h.installer.settings_apply("decoration")
    h.installer.settings_apply("vitral")
    state = load_state(h.roots)
    assert state is not None and state.vitral is not None
    state.vitral[DOLPHIN_SHORTCUT] = "[[1, 2]]"
    save_state(h.roots, state)
    before = h.home()
    with pytest.raises(InstallError, match="atalho inválido"):
        h.installer.uninstall()
    assert h.home() == before


def test_uninstall_without_busctl_is_refused_before_any_change(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("decoration")
    h.installer.settings_apply("vitral")
    h.runner.tools.discard("busctl")
    before = h.home()
    with pytest.raises(InstallError, match="busctl é preciso"):
        h.installer.uninstall()
    assert h.home() == before


def test_a_failure_midway_says_what_was_already_undone(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("decoration")
    h.installer.settings_apply("vitral")
    h.runner.failing.add("busctl")
    with pytest.raises(InstallError, match="Já desfeito e registrado: Decoração") as error:
        h.installer.uninstall()
    assert "nada foi alterado" not in str(error.value)
    h.runner.failing.clear()
    assert h.installer.uninstall() == 0, "a segunda vez conclui"
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == [META_E]


def test_a_replaced_service_file_does_not_block_the_revert(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("vitral")
    foreign = "[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/usr/bin/outro\n"
    (h.roots.data / VITRAL_SERVICE).write_text(foreign, encoding="utf-8")
    h.out.truncate(0)
    assert h.installer.settings_revert("vitral") == 0
    assert "foi trocado por outro arquivo depois do apply; fica como está" in h.out.getvalue()
    assert (h.roots.data / VITRAL_SERVICE).read_text(encoding="utf-8") == foreign
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == [META_E]
    assert mimeapps(h)[DEFAULTS]["inode/directory"] == "org.kde.dolphin.desktop"
    state = load_state(h.roots)
    assert state is not None and state.vitral is None


def test_when_vitral_does_not_get_meta_e_dolphin_keeps_it(installed: Harness) -> None:
    """Se o kglobalaccel não der a tecla ao Vitral, ela volta ao Dolphin: ninguém fica sem atalho."""
    h = installed
    h.runner.ignored_shortcuts.add(VITRAL_DESKTOP)
    with pytest.raises(InstallError, match="O atalho continua como estava"):
        h.installer.settings_apply("vitral")
    assert h.runner.shortcuts["org.kde.dolphin.desktop"] == [META_E]
    assert h.runner.signals.count(RELOAD) == 1, "o serviço já criado foi relido antes da falha"
    assert h.installer.settings_revert("vitral") == 0


def test_the_bus_rereads_after_the_service_is_written_and_after_it_is_removed(installed: Harness) -> None:
    h = installed
    seen: list[bool] = []
    run = h.runner.run

    def spy(args: list[str]) -> object:
        if args[0] == "dbus-send" and args[-1] == "org.freedesktop.DBus.ReloadConfig":
            seen.append((h.roots.data / VITRAL_SERVICE).exists())
        return run(args)

    h.runner.run = spy  # type: ignore[method-assign]
    h.installer.settings_apply("vitral")
    h.installer.settings_revert("vitral")
    assert seen == [True, False]


def test_doctor_warns_when_vitral_is_applied_but_gone(installed: Harness) -> None:
    h = installed
    h.installer.settings_apply("vitral")
    # O programa do Exec= num arquivo real (o PATH simulado aponta para /usr/bin, que não o tem).
    program = Path(h.env["HOME"]) / "bin-vitral"
    program.write_text("#!/bin/sh\n", encoding="utf-8")
    service = h.roots.data / VITRAL_SERVICE
    service.write_text(service.read_text(encoding="utf-8").replace("/usr/bin/vitral", str(program)), encoding="utf-8")

    def doctor() -> str:
        h.out.seek(0)
        h.out.truncate(0)
        h.installer.doctor()
        return h.out.getvalue()

    assert "[ok] Vitral aplicado: programa, .desktop e serviço D-Bus presentes" in doctor()
    h.runner.tools.discard("vitral")
    (h.roots.data / "applications" / VITRAL_DESKTOP).unlink()
    program.unlink()
    out = doctor()
    assert "[aviso] Vitral aplicado, mas o programa vitral não está no PATH" in out
    assert f"[aviso] Vitral aplicado, mas {VITRAL_DESKTOP} não está em nenhuma pasta applications" in out
    assert f"o serviço D-Bus inicia {program}, que não existe" in out
