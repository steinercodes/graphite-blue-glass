"""Script de sistema da tela de login (matiz_install.system) numa raiz falsa, com o systemctl simulado."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import stat
from collections.abc import Sequence
from pathlib import Path

import pytest

from matiz_install import system
from matiz_install.errors import InstallError
from matiz_install.system import CONFIG, DISPLAY_MANAGER, MARKER, STATE, System, config_text, theme_dirs

THEME_DIR, CURSOR_DIR = theme_dirs("Obsidiana")
CONFIG_TEXT = config_text("Obsidiana")


class FakeSystemctl:
    """enable/disable de gerenciadores de login: o link display-manager.service, como no systemd."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.calls: list[list[str]] = []
        self.failing: set[str] = set()
        self.checked: list[Path] = []
        self.theme_problems: list[str] = []

    def check_theme(self, theme: Path) -> list[str]:
        """No lugar do greeter real (precisa de root para rodar como sddm)."""
        self.checked.append(theme)
        return self.theme_problems

    def __call__(self, args: Sequence[str]) -> None:
        self.calls.append(list(args))
        assert args[0] == "systemctl" and args[1] in {"enable", "disable"}, args
        action, force, unit = args[1], "--force" in args, args[-1]
        if unit in self.failing:
            raise InstallError(f"systemctl {action} {unit} falhou (simulado)")
        link = self.root / DISPLAY_MANAGER
        if action == "disable":
            if link.is_symlink() and link.readlink().name == unit:
                link.unlink()
            return
        if link.is_symlink() and not force:
            raise InstallError(f"systemctl enable {unit} falhou: display-manager.service já existe")
        # --force troca o atalho de uma vez, como o systemd (sem instante sem gerenciador).
        temporary = link.with_name(".novo-atalho")
        temporary.symlink_to(f"/usr/lib/systemd/system/{unit}")
        temporary.replace(link)


def snapshot(root: Path) -> dict[str, str]:
    result = {}
    for path in sorted(root.rglob("*")):
        key = str(path.relative_to(root))
        if path.is_symlink():
            result[key] = f"-> {path.readlink()}"
        else:
            result[key] = "dir" if path.is_dir() else path.read_text("latin-1")
    return result


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return fake_root(tmp_path)


def fake_root(tmp_path: Path) -> Path:
    """Raiz falsa com systemd, os dois gerenciadores de login, o usuário sddm e o KWin."""
    base = tmp_path / "raiz"
    units = base / "usr/lib/systemd/system"
    units.mkdir(parents=True)
    for unit in ("sddm.service", "plasmalogin.service"):
        (units / unit).write_text("[Unit]\n", encoding="utf-8")
    (base / "etc/systemd/system").mkdir(parents=True)
    (base / DISPLAY_MANAGER).symlink_to("/usr/lib/systemd/system/plasmalogin.service")
    (base / "etc/passwd").write_text("root:x:0:0::/root:/bin/bash\nsddm:x:956:956::/var/lib/sddm:/usr/bin/nologin\n")
    (base / "usr/bin").mkdir(parents=True)
    (base / "usr/bin/kwin_wayland").write_text("", encoding="utf-8")
    return base


@pytest.fixture
def make(root: Path, built: Path):  # type: ignore[no-untyped-def]
    def factory(answer: bool = True) -> tuple[System, FakeSystemctl, io.StringIO]:
        out = io.StringIO()
        fake = FakeSystemctl(root)
        return System(root, built, out, fake, lambda _question: answer, fake.check_theme), fake, out

    return factory


def test_dry_run_changes_nothing(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, out = make()
    before = snapshot(root)
    assert sut.install("glass", dry_run=True) == 0
    assert snapshot(root) == before and fake.calls == []
    assert "/usr/share/sddm/themes/Obsidiana" in out.getvalue()


def test_install_copies_theme_cursors_and_config(make, root: Path, built: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("solid") == 0
    theme = root / THEME_DIR
    assert (theme / "Main.qml").read_bytes() == (built / "obsidiana/solid/sddm/Obsidiana/Main.qml").read_bytes()
    assert "blur: false" in (theme / "Style.qml").read_text(encoding="utf-8"), "o modo escolhido"
    assert (theme / MARKER).is_file() and (root / CURSOR_DIR / "cursors/left_ptr").is_file()
    assert stat.S_IMODE((theme / "Main.qml").stat().st_mode) == 0o644
    assert (root / CONFIG).read_text(encoding="utf-8") == CONFIG_TEXT
    assert fake.calls == [], "install não troca o gerenciador de login"
    assert sut.display_manager() == "plasmalogin.service"
    # Repetir com outro modo substitui as pastas do próprio script, sem sobras.
    (theme / "sobra.qml").write_text("x", encoding="utf-8")
    assert sut.install("glass") == 0
    assert not (theme / "sobra.qml").exists()
    assert "blur: true" in (theme / "Style.qml").read_text(encoding="utf-8")
    assert not list(theme.parent.glob(".Obsidiana*")), "sem pastas temporárias"


def test_refuses_a_theme_folder_it_did_not_create(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    (root / THEME_DIR).mkdir(parents=True)
    (root / THEME_DIR / "Main.qml").write_text("alheio", encoding="utf-8")
    before = snapshot(root)
    with pytest.raises(InstallError, match="não foi instalado por este script"):
        sut.install("glass")
    assert snapshot(root) == before


def test_refuses_a_foreign_config_file(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    (root / CONFIG).parent.mkdir(parents=True)
    (root / CONFIG).write_text("[Theme]\nCurrent=outro\n", encoding="utf-8")
    with pytest.raises(InstallError, match="não foi criado por este script"):
        sut.install("glass")
    assert not (root / THEME_DIR).exists()


def test_refuses_symlinks_in_the_build(make, root: Path, built: Path, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """O root não segue links de uma pasta que o usuário pode alterar."""
    sut, _, _ = make()
    link = built / "obsidiana/glass/sddm/Obsidiana/segredo"
    link.symlink_to("/etc/shadow")
    try:
        with pytest.raises(InstallError, match="link simbólico"):
            sut.install("glass")
    finally:
        link.unlink()
    assert not (root / THEME_DIR).exists()


def test_enable_and_revert(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, out = make()
    with pytest.raises(InstallError, match="rode `install` antes"):
        sut.enable()
    before = snapshot(root)
    assert sut.install("glass") == 0
    assert sut.enable() == 0
    assert sut.display_manager() == "sddm.service"
    assert (root / STATE).read_text(encoding="utf-8") == "plasmalogin.service\n"
    assert "Ctrl+Alt+F3" in out.getvalue(), "o caminho de volta aparece antes da troca"
    assert sut.enable() == 0 and len(fake.calls) == 2, "repetir não faz nada"
    assert sut.revert() == 0
    assert sut.display_manager() == "plasmalogin.service"
    for gone in (THEME_DIR, CURSOR_DIR, CONFIG, STATE):
        assert not (root / gone).exists(), gone
    # Só sobram as pastas-mãe vazias que o install criou (como as de qualquer pacote).
    assert {k: v for k, v in snapshot(root).items() if v != "dir"} == {k: v for k, v in before.items() if v != "dir"}
    assert sut.revert() == 0 and "Nada a desfazer" in out.getvalue()


def test_enable_refuses_a_theme_that_does_not_open(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0
    assert sut.enable(dry_run=True) == 0 and fake.checked == [], "a simulação não abre o greeter"
    fake.theme_problems = ["Fallback to embedded theme"]
    with pytest.raises(InstallError, match="não abriu sem erros"):
        sut.enable()
    assert fake.checked == [root / THEME_DIR], "o tema instalado, não o do build"
    assert fake.calls == [] and not (root / STATE).exists()
    assert sut.display_manager() == "plasmalogin.service"


GOOD = """Loading theme configuration from "/t/theme.conf"
Socket error:  "QLocalSocket::connectToServer: Invalid name"
Loading file:///t/Main.qml...
Adding view for "" QRect(0,0 800x800)
Signal received: SIGTERM
"""


def test_greeter_output_is_read_strictly() -> None:
    theme = Path("/t")
    assert system.greeter_problems(theme, 124, GOOD) == []
    assert system.greeter_problems(theme, 1, GOOD), "o greeter não pode sair sozinho"
    assert system.greeter_problems(theme, 124, GOOD.replace("Loading file", "Carregando")), "precisa carregar o tema"
    for bad in (
        "Fallback to embedded theme",
        "file:///t/Main.qml:12:5: Type Foo unavailable",
        "qt.svg: <input>:1:2: Could not resolve property",
        "file:///t/Background.qml:27:5: QML Image: Cannot open: file:///t/background.png",
    ):
        assert system.greeter_problems(theme, 124, GOOD + bad), bad


@pytest.mark.skipif(shutil.which(system.GREETER) is None, reason="sddm-greeter-qt6 (pacote sddm) não encontrado")
def test_real_greeter_check(built: Path, tmp_path: Path) -> None:
    """O greeter de verdade, como o usuário atual (o script usa o sddm): tema bom passa, quebrado não."""
    theme = tmp_path / "Obsidiana"
    shutil.copytree(built / "obsidiana/glass/sddm/Obsidiana", theme)
    assert system.check_theme(theme, user=None) == []
    with (theme / "Main.qml").open("a", encoding="utf-8") as handle:
        handle.write("Item { quebrado\n")
    problems = system.check_theme(theme, user=None)
    assert any("Fallback to embedded theme" in problem for problem in problems), problems


def test_failed_switch_goes_back(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0
    fake.failing.add("sddm.service")
    with pytest.raises(InstallError, match=r"sddm\.service"):
        sut.enable()
    assert sut.display_manager() == "plasmalogin.service", "o gerenciador anterior volta"
    assert not (root / STATE).exists()


def test_cancel_changes_nothing(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make(answer=False)
    before = snapshot(root)
    assert sut.install("glass") == 1
    assert snapshot(root) == before and fake.calls == []


def test_invalid_record_is_refused(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    (root / STATE).parent.mkdir(parents=True)
    (root / STATE).write_text("../../bin/sh\n", encoding="utf-8")
    with pytest.raises(InstallError, match="registro inválido"):
        sut.revert()
    assert fake.calls == []


def test_cli_needs_root_except_for_dry_run(built: Path) -> None:
    out = io.StringIO()
    assert system.main(["--build", str(built), "install", "--mode", "glass", "--dry-run"], out=out) == 0
    assert "Simulação" in out.getvalue()
    assert system.main(["--build", str(built), "install", "--mode", "glass", "--yes"], out=out) == 1


def test_cli_with_a_fake_root(root: Path, built: Path) -> None:
    out = io.StringIO()
    fake = FakeSystemctl(root)
    args = ["--build", str(built), "--root", str(root)]
    assert system.main([*args, "install", "--mode", "glass", "--yes"], out=out, run=fake) == 0
    assert system.main([*args, "enable", "--yes"], out=out, run=fake, check=fake.check_theme) == 0
    assert system.main([*args, "status"], out=out, run=fake) == 0
    assert "Gerenciador anterior registrado: plasmalogin.service" in out.getvalue()
    assert system.main([*args, "revert", "--yes"], out=out, run=fake) == 0
    assert FakeSystemctl(root).root.joinpath(DISPLAY_MANAGER).readlink().name == "plasmalogin.service"


# --- Revisão de 2026-12-16: segurança da leitura e trocas que não podem quebrar o login ------


def theme_copy(built: Path, tmp_path: Path) -> Path:
    """Um build próprio (cópia), para alterar sem afetar o `built` compartilhado."""
    target = tmp_path / "build"
    target.mkdir()
    shutil.copy2(built / "manifest.json", target / "manifest.json")
    for info in built.glob("*/theme.json"):
        (target / info.parent.name).mkdir()
        shutil.copy2(info, target / info.parent.name / "theme.json")
    for mode in ("glass",):
        shutil.copytree(built / "obsidiana" / mode / "sddm", target / "obsidiana" / mode / "sddm")
        shutil.copytree(built / "obsidiana" / mode / "home/.icons", target / "obsidiana" / mode / "home/.icons")
    return target


def test_refuses_a_symlinked_theme_folder(make, root: Path, built: Path, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """A própria pasta do tema (ou uma acima dela) trocada por link: o root não a segue."""
    sut, _, _ = make()
    build = theme_copy(built, tmp_path)
    real = tmp_path / "outro"
    (build / "obsidiana/glass/sddm/Obsidiana").rename(real)
    (build / "obsidiana/glass/sddm/Obsidiana").symlink_to(real)
    sut.build = build
    with pytest.raises(InstallError, match="link simbólico no caminho"):
        sut.install("glass")
    assert not (root / THEME_DIR).exists()


def test_refuses_a_fifo_without_hanging(make, root: Path, built: Path, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    build = theme_copy(built, tmp_path)
    os.mkfifo(build / "obsidiana/glass/sddm/Obsidiana/fila")
    sut.build = build
    with pytest.raises(InstallError, match="não é arquivo comum"):
        sut.install("glass")


def test_refuses_hard_links(make, root: Path, built: Path, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    build = theme_copy(built, tmp_path)
    os.link(build / "obsidiana/glass/sddm/Obsidiana/Main.qml", tmp_path / "outro-nome")
    sut.build = build
    with pytest.raises(InstallError, match="link físico"):
        sut.install("glass")


def test_what_is_installed_is_what_was_read_before_confirming(  # type: ignore[no-untyped-def]
    make, root: Path, built: Path, tmp_path: Path
) -> None:
    """Trocar um arquivo por um link durante o "Continuar?" não muda o que vai para /usr/share."""
    build = theme_copy(built, tmp_path)
    main = build / "obsidiana/glass/sddm/Obsidiana/Main.qml"
    original = main.read_bytes()
    secret = tmp_path / "segredo"
    secret.write_text("chave privada", encoding="utf-8")

    def swap(_question: str) -> bool:
        main.unlink()
        main.symlink_to(secret)
        return True

    sut, _, _ = make()
    sut.build, sut.confirm = build, swap
    assert sut.install("glass") == 0
    assert (root / THEME_DIR / "Main.qml").read_bytes() == original


def test_installed_files_are_readable_by_sddm_whatever_the_umask(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    previous = os.umask(0o077)
    try:
        assert sut.install("glass") == 0
    finally:
        os.umask(previous)
    for path in [root / THEME_DIR, *(root / THEME_DIR).rglob("*"), *(root / CURSOR_DIR).rglob("*")]:
        expected = 0o755 if path.is_dir() else 0o644
        assert stat.S_IMODE(path.stat().st_mode) == expected, path


def test_leftovers_of_an_interrupted_install_do_not_block(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    assert sut.install("glass") == 0
    for name in (".Obsidiana.antigo", ".Obsidiana.novo"):
        (root / THEME_DIR).with_name(name).mkdir()
        ((root / THEME_DIR).with_name(name) / "sobra").write_text("x", encoding="utf-8")
    assert sut.install("solid") == 0
    assert sorted(p.name for p in (root / THEME_DIR).parent.iterdir()) == ["Obsidiana"]


def test_reinstall_while_sddm_is_active_checks_the_new_theme_first(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0 and sut.enable() == 0
    before = (root / THEME_DIR / "Style.qml").read_bytes()
    fake.checked.clear()
    fake.theme_problems = ["Fallback to embedded theme"]
    with pytest.raises(InstallError, match="o atual fica"):
        sut.install("solid")
    assert fake.checked == [(root / THEME_DIR).with_name(".Obsidiana.novo")], "testa a cópia nova, antes da troca"
    assert (root / THEME_DIR / "Style.qml").read_bytes() == before
    assert not (root / THEME_DIR).with_name(".Obsidiana.novo").exists()


def test_switch_never_leaves_no_display_manager(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    """enable --force troca o atalho de uma vez; desligar o anterior falhar não desfaz a troca."""
    sut, fake, out = make()
    assert sut.install("glass") == 0
    fake.failing.add("plasmalogin.service")
    assert sut.enable() == 0
    assert sut.display_manager() == "sddm.service"
    assert fake.calls[0] == ["systemctl", "enable", "--force", "sddm.service"], "liga o novo antes de desligar o antigo"
    assert "Aviso" in out.getvalue()


def test_revert_refuses_when_the_previous_manager_is_gone(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0 and sut.enable() == 0
    (root / "usr/lib/systemd/system/plasmalogin.service").unlink()
    calls = len(fake.calls)
    with pytest.raises(InstallError, match="sem login gráfico"):
        sut.revert()
    assert sut.display_manager() == "sddm.service" and len(fake.calls) == calls
    assert (root / THEME_DIR).exists(), "o tema em uso fica"


def test_revert_recovers_an_interrupted_switch(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    """Sem gerenciador ativo (troca interrompida à mão), o revert religa o registrado."""
    sut, _, _ = make()
    assert sut.install("glass") == 0 and sut.enable() == 0
    (root / DISPLAY_MANAGER).unlink()
    assert sut.revert() == 0
    assert sut.display_manager() == "plasmalogin.service"


def test_revert_leaves_a_manager_chosen_later_by_hand(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    assert sut.install("glass") == 0 and sut.enable() == 0
    (root / "usr/lib/systemd/system/gdm.service").write_text("[Unit]\n", encoding="utf-8")
    (root / DISPLAY_MANAGER).unlink()
    (root / DISPLAY_MANAGER).symlink_to("/usr/lib/systemd/system/gdm.service")
    assert sut.revert() == 0
    assert sut.display_manager() == "gdm.service"


def test_enable_refuses_a_masked_or_odd_display_manager(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0
    (root / DISPLAY_MANAGER).unlink()
    (root / DISPLAY_MANAGER).symlink_to("/dev/null")
    with pytest.raises(InstallError, match="não aponta para um gerenciador"):
        sut.enable()
    assert fake.calls == [] and not (root / STATE).exists()


@pytest.mark.parametrize("missing", ["usr/bin/kwin_wayland", "etc/passwd"])
def test_enable_needs_the_compositor_and_the_sddm_user(make, root: Path, missing: str) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0
    (root / missing).unlink()
    with pytest.raises(InstallError, match="falta"):
        sut.enable()
    assert fake.calls == []


def test_config_comes_last_and_older_versions_are_removed(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, out = make()
    assert CONFIG.name.startswith("zz-"), "depois do kde_settings.conf do módulo de configurações"
    assert sut.install("glass") == 0
    (root / CONFIG).write_text(system.CONFIG_HEADER + " versão antiga\n[Theme]\nCurrent=Obsidiana\n")
    (root / "etc/sddm.conf").write_text("[Theme]\nCurrent=breeze\n", encoding="utf-8")
    assert sut.status() == 0 and "vence" in out.getvalue(), "avisa quando /etc/sddm.conf manda mais"
    assert sut.revert() == 0
    assert not (root / CONFIG).exists()


def test_status_json_for_the_editor(root: Path, built: Path) -> None:
    fake = FakeSystemctl(root)
    args = ["--build", str(built), "--root", str(root)]

    def status() -> tuple[int, dict[str, object]]:
        out = io.StringIO()
        code = system.main([*args, "status", "--json"], out=out, run=fake)
        return code, json.loads(out.getvalue())

    assert status() == (
        0,
        {
            "display_manager": "plasmalogin.service",
            "theme": False,
            "cursors": False,
            "config": False,
            "installed": [],
            "overridden": False,
            "previous": None,
            "problem": "",
        },
    )
    assert system.main([*args, "install", "--mode", "glass", "--yes"], out=io.StringIO(), run=fake) == 0
    assert system.main([*args, "enable", "--yes"], out=io.StringIO(), run=fake, check=fake.check_theme) == 0
    code, data = status()
    assert code == 0 and data["display_manager"] == "sddm.service" and data["previous"] == "plasmalogin.service"
    assert data["theme"] and data["cursors"] and data["config"]
    assert data["installed"] == ["usr/share/sddm/themes/Obsidiana", "usr/share/icons/Obsidiana-cursors"]
    (root / STATE).write_text("null\n", encoding="utf-8")
    code, data = status()
    assert code == 1 and "registro inválido" in str(data["problem"]) and data["previous"] is None


def test_status_survives_an_invalid_record(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, out = make()
    (root / STATE).parent.mkdir(parents=True)
    (root / STATE).write_text("null\n", encoding="utf-8")
    assert sut.status() == 1 and "registro inválido" in out.getvalue()


# --- Vários temas (ADR 0018) -----------------------------------------------------


def test_switching_the_login_theme_removes_the_other_theme_after_the_config(root: Path, built: Path) -> None:
    fake = FakeSystemctl(root)
    first = System(root, built, io.StringIO(), fake, lambda _q: True, fake.check_theme)
    assert first.install("glass") == 0
    out = io.StringIO()
    brasa = System(root, built, out, fake, lambda _q: True, fake.check_theme, "brasa")
    assert brasa.install("solid") == 0
    assert f"remover /{THEME_DIR} (de outro tema), depois da troca" in out.getvalue()
    new_theme, new_cursors = theme_dirs("Brasa")
    assert (root / new_theme / "Main.qml").read_bytes() == (built / "brasa/solid/sddm/Brasa/Main.qml").read_bytes()
    assert (root / CONFIG).read_text(encoding="utf-8") == config_text("Brasa")
    assert not (root / THEME_DIR).exists() and not (root / CURSOR_DIR).exists()
    assert brasa.installed() == [new_theme, new_cursors]
    assert brasa.configured() == new_theme
    assert brasa.revert() == 0
    assert not (root / new_theme).exists() and not (root / new_cursors).exists() and not (root / CONFIG).exists()


def test_installed_lists_only_marked_folders(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    assert sut.install("glass") == 0
    themes = root / THEME_DIR.parent
    (themes / "breeze").mkdir()  # do sistema: sem marcador
    hidden = themes / ".Obsidiana.novo"  # pasta temporária de uma troca (`_stage`)
    shutil.copytree(root / THEME_DIR, hidden)
    (themes / "atalho").symlink_to(root / THEME_DIR)
    assert sut.installed() == [THEME_DIR, CURSOR_DIR]


def test_configured_reads_only_our_config(make, root: Path) -> None:  # type: ignore[no-untyped-def]
    sut, _, _ = make()
    assert sut.configured() is None
    assert sut.install("glass") == 0
    assert sut.configured() == THEME_DIR
    # A pasta dos cursores tem o marcador: só a recusa do nome com barra a impede de virar o tema.
    traversal = config_text("Obsidiana").replace("Current=Obsidiana", f"Current=../../icons/{CURSOR_DIR.name}")
    assert traversal != config_text("Obsidiana")
    (root / CONFIG).write_text(traversal, encoding="utf-8")
    assert sut.configured() is None, "um nome com barra nunca vira caminho"
    (root / CONFIG).write_text("[Theme]\nCurrent=Obsidiana\n", encoding="utf-8")
    assert sut.configured() is None, "arquivo de outra origem"


def test_unknown_login_theme_changes_nothing(root: Path, built: Path) -> None:
    fake = FakeSystemctl(root)
    before = snapshot(root)
    sut = System(root, built, io.StringIO(), fake, lambda _q: True, fake.check_theme, "sumido")
    with pytest.raises(InstallError, match="o tema 'sumido' não está no build"):
        sut.install("glass")
    assert snapshot(root) == before


def test_command_line_refuses_an_invalid_theme_name(
    root: Path, built: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = snapshot(root)
    args = ["--build", str(built), "--root", str(root), "install", "--theme", "../x", "--mode", "glass", "--yes"]
    assert system.main(args, out=io.StringIO(), run=FakeSystemctl(root)) == 2
    assert "nome de tema inválido: '../x'" in capsys.readouterr().err
    assert snapshot(root) == before


# --- Build do usuário lido como root (revisão de 2026-12-16) ----------------------------------


def broken_build(built: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "build"
    shutil.copytree(built, copy, symlinks=True)
    return copy


def run_install(root: Path, build: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    out = io.StringIO()
    args = ["--build", str(build), "--root", str(root), "install", "--mode", "glass", "--yes"]
    code = system.main(args, out=out, run=FakeSystemctl(root), check=FakeSystemctl(root).check_theme)
    return code, out.getvalue() + capsys.readouterr().err


def test_unreadable_manifest_is_an_error_message_not_a_traceback(
    root: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = broken_build(built, tmp_path)
    (build / "manifest.json").write_text("{ruim", encoding="utf-8")
    before = snapshot(root)
    code, text = run_install(root, build, capsys)
    assert code == 1 and "manifesto ilegível" in text and "make build" in text
    assert snapshot(root) == before


@pytest.mark.parametrize("link", ["manifest.json", "obsidiana", "obsidiana/theme.json"])
def test_links_inside_the_build_are_refused(
    root: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], link: str
) -> None:
    build = broken_build(built, tmp_path)
    target = build / link
    moved = target.with_name(target.name + ".real")
    target.rename(moved)
    target.symlink_to(moved)
    before = snapshot(root)
    code, text = run_install(root, build, capsys)
    assert code == 1 and "link simbólico no build" in text
    assert snapshot(root) == before


def test_theme_names_that_could_forge_the_plan_are_refused(
    root: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = broken_build(built, tmp_path)
    info = build / "obsidiana/theme.json"
    forged = {"slug": "obsidiana", "name": "Obsidiana\n  - nada a remover\x1b[2K", "id": "Obsidiana"}
    info.write_text(json.dumps(forged), encoding="utf-8")
    manifest = json.loads((build / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["obsidiana/theme.json"] = hashlib.sha256(info.read_bytes()).hexdigest()
    (build / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    code, text = run_install(root, build, capsys)
    assert code == 1 and "theme.json: inválido" in text


def test_a_folder_chosen_by_hand_in_sddm_conf_is_kept(make, root: Path, built: Path) -> None:  # type: ignore[no-untyped-def]
    sut, fake, _ = make()
    assert sut.install("glass") == 0
    (root / "etc/sddm.conf").write_text("[Theme]\nCurrent=Obsidiana\n", encoding="utf-8")
    out = io.StringIO()
    brasa = System(root, built, out, fake, lambda _q: True, fake.check_theme, "brasa")
    assert brasa.install("glass") == 0
    assert "manter /usr/share/sddm/themes/Obsidiana (de outro tema): /etc/sddm.conf a escolhe" in out.getvalue()
    assert (root / THEME_DIR / "Main.qml").is_file(), "o SDDM continua achando o tema escolhido à mão"
    assert not (root / CURSOR_DIR).exists()
    assert brasa.revert() == 0
    assert not (root / THEME_DIR).exists(), "o revert remove todas as pastas do Matiz"
