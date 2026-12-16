"""`vitral apply`/`revert`: Vitral como gerenciador de arquivos padrão, com o KDE simulado."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from gbg_install import cli
from gbg_install.errors import InstallError
from gbg_install.installer import SERVICE_HEADER, VITRAL_DESKTOP, VITRAL_SERVICE
from gbg_install.state import load_state
from tests.fakes import read_ini
from tests.test_installer import Harness

MIMEAPPS = "mimeapps.list"
DEFAULTS = "Default Applications"
# Associações do usuário antes do `vitral apply`: o Dolphin para pastas e outras alheias.
BEFORE = (
    "[Added Associations]\ntext/plain=org.kde.kate.desktop;\n\n"
    "[Default Applications]\ninode/directory=org.kde.dolphin.desktop\ntext/plain=org.kde.kate.desktop\n"
)
REPO_DESKTOP = Path(__file__).resolve().parents[1] / "vitral" / VITRAL_DESKTOP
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
    assert state.vitral == {f"{MIMEAPPS}/{DEFAULTS}/inode/directory": "org.kde.dolphin.desktop"}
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
