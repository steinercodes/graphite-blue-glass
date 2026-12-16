"""Tela de login do SDDM no sistema (ADR 0016): instala o tema e troca o gerenciador de login.

Roda como root (`pkexec scripts/matiz-system ...`), separado do `matiz-install`, que só escreve na
pasta pessoal. Comandos:

- `install --mode M`: copia o tema do SDDM e os cursores do build para /usr/share e escolhe o
  tema num arquivo próprio em /etc/sddm.conf.d (o SDDM lê os arquivos de lá por cima dos do
  pacote). Não troca o gerenciador de login.
- `enable`: troca o gerenciador de login atual (o Plasma Login Manager, no desktop de
  referência) pelo SDDM, no próximo boot, e registra o anterior.
- `revert`: volta ao gerenciador registrado e remove o que `install` criou.
- `status`: mostra o que está instalado e o gerenciador ativo.

Segurança: o root lê de uma pasta que o usuário pode alterar. Cada pasta e arquivo do build é
aberto sem seguir links simbólicos em nenhum nível do caminho; só arquivos comuns, do dono do
build e com um único nome (sem links físicos) são aceitos; tudo é lido para a memória antes da
confirmação e gravado de lá, então trocar arquivos depois disso não muda o que é instalado.
Isto não protege contra quem já pode alterar o próprio script (ele roda do repositório): use-o
só num repositório que só você altera (docs/installation.md).

Anti-quebra: a troca do gerenciador é um único `systemctl enable --force`, que substitui o
atalho display-manager.service de uma vez (nunca fica sem gerenciador), com Ctrl+C e sinais
adiados durante a troca. Só pastas com o marcador do projeto são substituídas ou removidas.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import TextIO

from matiz.fsutil import atomic_write
from matiz.i18n import _
from matiz.themes import DEFAULT_THEME, SLUG
from matiz_install import YES_ANSWERS
from matiz_install.artifacts import ThemeInfo, build_themes
from matiz_install.errors import InstallError

# O tema e os cursores têm o id do tema do build (ADR 0018): /usr/share/sddm/themes/<id> e
# /usr/share/icons/<id>-cursors. Os deste script são reconhecidos pelo marcador.
THEMES_ROOT = Path("usr/share/sddm/themes")
ICONS_ROOT = Path("usr/share/icons")
MARKER = ".matiz"
MARKER_TEXT = b"Instalado por scripts/matiz-system (Matiz). Removido por `matiz-system revert`.\n"
# Marca e cabeçalho de antes do Matiz (ADR 0017): o que já foi instalado continua sendo reconhecido.
LEGACY_MARKERS = (".graphite-blue-glass",)
# O SDDM lê /usr/lib/sddm/sddm.conf.d, depois /etc/sddm.conf.d em ordem alfabética (o último
# vence) e por fim /etc/sddm.conf. "zz-" deixa este arquivo depois do kde_settings.conf que o
# módulo de configurações do SDDM grava.
CONFIG = Path("etc/sddm.conf.d/zz-graphite-blue.conf")
MAIN_CONFIG = Path("etc/sddm.conf")
CONFIG_HEADER = "# Matiz: tela de login."
LEGACY_CONFIG_HEADERS = ("# Graphite Blue Glass: tela de login.",)
# InputMethod vazio: o tema não tem teclado virtual, e o do pacote do CachyOS
# (qtvirtualkeyboard) ficaria sem painel.
CONFIG_TEMPLATE = """{header} Criado por scripts/matiz-system; `matiz-system revert` remove.
[Theme]
Current={theme}
CursorTheme={cursors}

[General]
InputMethod=
"""


def theme_dirs(theme_id: str) -> tuple[Path, Path]:
    """Onde vão o tema do SDDM e os cursores de um tema."""
    return THEMES_ROOT / theme_id, ICONS_ROOT / f"{theme_id}-cursors"


def config_text(theme_id: str) -> str:
    theme, cursors = theme_dirs(theme_id)
    return CONFIG_TEMPLATE.format(header=CONFIG_HEADER, theme=theme.name, cursors=cursors.name)


# Registro do gerenciador de antes; mantém o nome de antes do Matiz para não perder o caminho de volta (ADR 0017).
STATE = Path("var/lib/graphite-blue-glass/display-manager")
DISPLAY_MANAGER = Path("etc/systemd/system/display-manager.service")
UNIT_DIRS = (Path("usr/lib/systemd/system"), Path("etc/systemd/system"))
SDDM_UNIT = "sddm.service"
SDDM_USER = "sddm"
# O SDDM do CachyOS roda o greeter dentro do KWin (/usr/lib/sddm/sddm.conf.d/zz-wayland.conf).
COMPOSITOR = Path("usr/bin/kwin_wayland")
MODES = ("glass", "solid")
UNIT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9@._-]*\.service")
MAX_TREE_BYTES = 256 * 1024 * 1024
DEFERRED_SIGNALS = {signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT}

Runner = Callable[[Sequence[str]], None]
# Abre o tema no greeter de verdade e devolve os problemas encontrados (lista vazia: ok).
ThemeCheck = Callable[[Path], list[str]]
GREETER = "sddm-greeter-qt6"
GREETER_SECONDS = 8
Tree = dict[PurePosixPath, bytes]


def run_command(args: Sequence[str]) -> None:
    """Roda um comando do sistema; a saída de erro vai junto na exceção."""
    try:
        done = subprocess.run(list(args), capture_output=True, text=True, timeout=60, check=False)
    except FileNotFoundError:
        raise InstallError(_("{command}: comando não encontrado").format(command=args[0])) from None
    except subprocess.TimeoutExpired:
        raise InstallError(_("{command} não terminou em 60 s").format(command=" ".join(args))) from None
    if done.returncode != 0:
        raise InstallError(
            _("{command} falhou (código {code}): {detail}").format(
                command=" ".join(args), code=done.returncode, detail=done.stderr.strip()
            )
        )


def greeter_problems(theme: Path, returncode: int, output: str) -> list[str]:
    """Lê a saída do `sddm-greeter-qt6 --test-mode` encerrado pelo `timeout` (código 124).

    O SDDM 0.21, quando o Main.qml do tema falha, volta ao tema embutido ("Fallback to embedded
    theme") e segue rodando: só a saída mostra o problema.
    """
    problems = []
    if returncode != 124:
        problems.append(_("o greeter saiu sozinho (código {code}) em vez de seguir aberto").format(code=returncode))
    if f"Loading {theme.as_uri()}/Main.qml" not in output:
        problems.append(_("o greeter não carregou {path}").format(path=f"{theme}/Main.qml"))
    problems += [
        line.strip()
        for line in output.splitlines()
        if ".qml:" in line or "qt.svg" in line or "Fallback to embedded theme" in line or "Cannot open" in line
    ]
    return problems


def check_theme(theme: Path, user: str | None = SDDM_USER) -> list[str]:
    """Abre o tema no greeter real, sem tela, como o usuário do SDDM (prova também as permissões).

    `timeout` encerra o greeter (e o `runuser`) depois de alguns segundos: ele não sai sozinho.
    Não prova o compositor da tela de verdade (KWin na placa de vídeo), só o tema.
    """
    if shutil.which(GREETER) is None:
        return [_("{command} não encontrado (pacote sddm)").format(command=GREETER)]
    command = ["timeout", "-k", "2", str(GREETER_SECONDS)]
    if user is not None:
        command = ["runuser", "-u", user, "--", *command]
    env = {
        "PATH": "/usr/local/sbin:/usr/local/bin:/usr/bin",
        "LANG": "C.UTF-8",
        "HOME": "/var/lib/sddm" if user else os.environ.get("HOME", "/"),
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
    }
    try:
        done = subprocess.run(
            [
                *command,
                "env",
                "-i",
                *[f"{k}={v}" for k, v in env.items()],
                GREETER,
                "--test-mode",
                "--theme",
                str(theme),
            ],
            capture_output=True,
            text=True,
            timeout=GREETER_SECONDS + 20,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return [_("o teste no greeter não rodou: {error}").format(error=exc)]
    return greeter_problems(theme, done.returncode, done.stdout + done.stderr)


# --- leitura segura do build -----------------------------------------------------------------

_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


def _open_dir(path: Path) -> int:
    """Abre `path` (absoluto) componente a componente, sem seguir link simbólico em nenhum nível."""
    if not path.is_absolute():
        raise InstallError(_("{path}: caminho do build precisa ser absoluto").format(path=path))
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in path.parts[1:]:
            child = os.open(part, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
    except OSError as exc:
        os.close(fd)
        raise InstallError(
            _("{path}: não é uma pasta comum (há link simbólico no caminho?): {error}; nada foi alterado").format(
                path=path, error=exc.strerror
            )
        ) from None
    return fd


def read_tree(source: Path) -> Tree:
    """Lê a pasta inteira para a memória: só pastas e arquivos comuns, do dono da pasta, sem links."""
    root_fd = _open_dir(source)
    files: Tree = {}
    try:
        owner = os.fstat(root_fd).st_uid
        total = 0

        def walk(fd: int, relative: PurePosixPath) -> None:
            nonlocal total
            for name in sorted(os.listdir(fd)):
                where = f"{source}/{relative / name}"
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    child = os.open(name, _DIR_FLAGS, dir_fd=fd)
                    try:
                        walk(child, relative / name)
                    finally:
                        os.close(child)
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise InstallError(
                        _("{path}: não é arquivo comum (link simbólico, FIFO...); nada foi alterado").format(path=where)
                    )
                handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=fd)
                try:
                    opened = os.fstat(handle)
                    if not stat.S_ISREG(opened.st_mode) or opened.st_uid != owner or opened.st_nlink != 1:
                        raise InstallError(
                            _("{path}: arquivo de outro dono ou com link físico; nada foi alterado").format(path=where)
                        )
                    total += opened.st_size
                    if total > MAX_TREE_BYTES:
                        raise InstallError(
                            _("{path}: mais de {size} MiB; nada foi alterado").format(
                                path=source, size=MAX_TREE_BYTES // 2**20
                            )
                        )
                    with os.fdopen(os.dup(handle), "rb") as stream:
                        files[relative / name] = stream.read(opened.st_size + 1)
                    if len(files[relative / name]) != opened.st_size:
                        raise InstallError(_("{path}: mudou durante a leitura; nada foi alterado").format(path=where))
                finally:
                    os.close(handle)

        walk(root_fd, PurePosixPath())
    finally:
        os.close(root_fd)
    return files


@contextmanager
def deferred_signals() -> Iterator[None]:
    """Adia Ctrl+C e sinais de término durante um passo que não pode parar no meio."""
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, DEFERRED_SIGNALS)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


@dataclass
class System:
    root: Path
    build: Path
    out: TextIO
    run: Runner = run_command
    confirm: Callable[[str], bool] = field(default=lambda _question: True)
    check: ThemeCheck = check_theme
    theme: str = DEFAULT_THEME

    def path(self, relative: Path) -> Path:
        return self.root / relative

    def _say(self, text: str) -> None:
        print(text, file=self.out)

    # --- leitura ----------------------------------------------------------

    def display_manager(self) -> str | None:
        """Unidade apontada por display-manager.service (o gerenciador de login ativo)."""
        link = self.path(DISPLAY_MANAGER)
        return link.readlink().name if link.is_symlink() else None

    def has_unit(self, unit: str) -> bool:
        return any(self.path(folder / unit).is_file() for folder in UNIT_DIRS)

    def has_user(self, name: str) -> bool:
        passwd = self.path(Path("etc/passwd"))
        lines = passwd.read_text(encoding="utf-8").splitlines() if passwd.is_file() else []
        return any(line.split(":", 1)[0] == name for line in lines)

    def ours(self, folder: Path) -> bool:
        return any((self.path(folder) / marker).is_file() for marker in (MARKER, *LEGACY_MARKERS))

    def our_config(self) -> bool:
        config = self.path(CONFIG)
        headers = (CONFIG_HEADER, *LEGACY_CONFIG_HEADERS)
        return config.is_file() and config.read_text(encoding="utf-8").startswith(headers)

    def installed(self) -> list[Path]:
        """As pastas de tema e de cursores deste script (com o marcador), de qualquer tema."""
        found = []
        for root in (THEMES_ROOT, ICONS_ROOT):
            base = self.path(root)
            if not base.is_dir():
                continue
            for entry in sorted(base.iterdir()):
                # As pastas temporárias de `_stage` e `_swap` começam com ponto.
                visible = not entry.name.startswith(".") and entry.is_dir() and not entry.is_symlink()
                if visible and self.ours(root / entry.name):
                    found.append(root / entry.name)
        return found

    def configured(self) -> Path | None:
        """A pasta do tema que a configuração deste script escolhe, se for deste script."""
        if not self.our_config():
            return None
        for line in self.path(CONFIG).read_text(encoding="utf-8").splitlines():
            name = line.removeprefix("Current=").strip() if line.startswith("Current=") else ""
            if name and "/" not in name and name not in {".", ".."} and self.ours(THEMES_ROOT / name):
                return THEMES_ROOT / name
        return None

    def _info(self) -> ThemeInfo:
        themes = {info.slug: info for info in build_themes(self.build)}
        if self.theme not in themes:
            listed = ", ".join(sorted(themes)) or _("nenhum")
            raise InstallError(
                _("{build}: o tema {theme!r} não está no build (temas: {themes}); rode `make build`").format(
                    build=self.build, theme=self.theme, themes=listed
                )
            )
        return themes[self.theme]

    def recorded(self) -> str | None:
        state = self.path(STATE)
        if not state.exists():
            return None
        unit = state.read_text(encoding="utf-8").strip()
        if UNIT_NAME.fullmatch(unit) is None or unit == SDDM_UNIT:
            raise InstallError(
                _("{path}: registro inválido ({unit!r}); confira, apague o arquivo e tente de novo").format(
                    path=state, unit=unit
                )
            )
        return unit

    def _chosen_by_main_config(self) -> set[str]:
        """Pastas que /etc/sddm.conf escolhe à mão (Current= e CursorTheme=): uma troca não as remove."""
        main_config = self.path(MAIN_CONFIG)
        if not main_config.is_file():
            return set()
        names = set()
        for line in main_config.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() in {"Current", "CursorTheme"} and value.strip():
                names.add(value.strip())
        return names

    def _overridden(self) -> bool:
        """/etc/sddm.conf é lido por último: um Current= nele vence o deste script."""
        main_config = self.path(MAIN_CONFIG)
        if not main_config.is_file():
            return False
        return any(line.strip().startswith("Current=") for line in main_config.read_text(encoding="utf-8").splitlines())

    # --- passos -----------------------------------------------------------

    def _read_sources(self, info: ThemeInfo, mode: str) -> dict[Path, Tree]:
        if mode not in MODES:
            raise InstallError(
                _("modo desconhecido: {mode!r} (válidos: {modes})").format(mode=mode, modes=", ".join(MODES))
            )
        theme_dir, cursor_dir = theme_dirs(info.id)
        built = self.build / info.slug / mode
        sources = {
            theme_dir: (built / "sddm" / theme_dir.name, PurePosixPath("Main.qml")),
            cursor_dir: (built / "home/.icons" / cursor_dir.name, PurePosixPath("cursors/left_ptr")),
        }
        trees = {}
        for target, (source, required) in sources.items():
            if not (source / required).is_file():
                raise InstallError(
                    _("{path}: build incompleto; rode `make build`. Nada foi alterado.").format(path=source)
                )
            trees[target] = read_tree(source)
            if required not in trees[target]:
                raise InstallError(_("{path}: falta {file}; nada foi alterado").format(path=source, file=required))
        return trees

    def _stage(self, files: Tree, target: Path) -> Path:
        """Grava `files` numa pasta temporária ao lado de `target`, com dono root e leitura para todos."""
        staging = target.with_name(f".{target.name}.novo")
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True)
        staging.chmod(0o755)
        for relative, data in {**files, PurePosixPath(MARKER): MARKER_TEXT}.items():
            path = staging.joinpath(*relative.parts)
            for folder in reversed(path.relative_to(staging).parents[:-1]):
                directory = staging / folder
                if not directory.exists():
                    directory.mkdir()
                    directory.chmod(0o755)
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644)
            with os.fdopen(handle, "wb") as stream:
                os.fchmod(stream.fileno(), 0o644)
                stream.write(data)
        return staging

    def _swap(self, staging: Path, target: Path) -> None:
        old = target.with_name(f".{target.name}.antigo")
        if old.exists():
            shutil.rmtree(old)
        os.sync()
        with deferred_signals():
            if target.exists():
                target.rename(old)
            staging.rename(target)
        if old.exists():
            shutil.rmtree(old)

    def install(self, mode: str, *, dry_run: bool = False) -> int:
        info = self._info()
        theme_dir, cursor_dir = theme_dirs(info.id)
        for target in (theme_dir, cursor_dir):
            if self.path(target).exists() and not self.ours(target):
                raise InstallError(
                    _("{path} já existe e não foi instalado por este script; nada foi alterado").format(
                        path=f"/{target}"
                    )
                )
        # Um arquivo de versão anterior deste script (mesmo cabeçalho) é substituído; outro, não.
        if self.path(CONFIG).exists() and not self.our_config():
            raise InstallError(
                _("{path} já existe e não foi criado por este script; nada foi alterado").format(path=f"/{CONFIG}")
            )
        trees = self._read_sources(info, mode)
        # As pastas de outro tema deste script saem depois que a configuração aponta para o novo.
        chosen = self._chosen_by_main_config()
        leaving = [folder for folder in self.installed() if folder not in trees and folder.name not in chosen]
        kept = [folder for folder in self.installed() if folder not in trees and folder.name in chosen]
        self._say(_("Instalar a tela de login {theme} (modo {mode}):").format(theme=info.name, mode=mode))
        for target, files in trees.items():
            self._say(
                _("  - {path} ({count} arquivos de {source})").format(
                    path=f"/{target}", count=len(files), source=self.build / info.slug / mode
                )
            )
        self._say(
            _("  - {path}: tema {theme} e cursores {cursors}").format(
                path=f"/{CONFIG}", theme=theme_dir.name, cursors=cursor_dir.name
            )
        )
        for folder in leaving:
            self._say(_("  - remover {path} (de outro tema), depois da troca").format(path=f"/{folder}"))
        for folder in kept:
            self._say(
                _("  - manter {path} (de outro tema): {config} a escolhe; `revert` a remove").format(
                    path=f"/{folder}", config=f"/{MAIN_CONFIG}"
                )
            )
        if self._overridden():
            self._say(
                _("Aviso: {config} escolhe outro tema (Current=) e vence este arquivo.").format(
                    config=f"/{MAIN_CONFIG}"
                )
            )
        live = self.display_manager() == SDDM_UNIT
        if live:
            self._say(_("O SDDM já é o gerenciador: o tema novo é aberto no greeter de teste antes de substituir."))
        else:
            self._say(_("O gerenciador de login não muda; use `enable` para trocar."))
        if dry_run:
            self._say(_("Simulação: nada foi alterado."))
            return 0
        if not self.confirm(_("Continuar?")):
            self._say(_("Cancelado: nada foi alterado."))
            return 1
        staged = {}
        try:
            for target, files in trees.items():
                self.path(target).parent.mkdir(parents=True, exist_ok=True)
                staged[target] = self._stage(files, self.path(target))
            if live:
                problems = self.check(staged[theme_dir])
                if problems:
                    listed = "\n  ".join(problems)
                    raise InstallError(
                        _("o tema novo não abriu sem erros no greeter; o atual fica:\n  {problems}").format(
                            problems=listed
                        )
                    )
        except BaseException:
            for staging in staged.values():
                shutil.rmtree(staging, ignore_errors=False)
            raise
        for target, staging in staged.items():
            self._swap(staging, self.path(target))
        self.path(CONFIG).parent.mkdir(parents=True, exist_ok=True)
        atomic_write(self.path(CONFIG), config_text(info.id).encode("utf-8"), 0o644)
        for folder in leaving:
            shutil.rmtree(self.path(folder))
        self._say(_("Concluído: tema instalado."))
        return 0

    def _switch(self, to: str, away: str | None) -> None:
        """Aponta display-manager.service para `to` num passo só; depois desliga `away`."""
        with deferred_signals():
            self.run(["systemctl", "enable", "--force", to])
        if self.display_manager() != to:
            raise InstallError(
                _("depois de `systemctl enable --force {unit}`, o gerenciador ativo é {active}").format(
                    unit=to, active=self.display_manager()
                )
            )
        if away is not None:
            try:
                self.run(["systemctl", "disable", away])
            except InstallError as exc:
                # O atalho já aponta para `to`; o outro só fica com o próprio arquivo ligado.
                self._say(_("Aviso: {error}. O gerenciador ativo já é {unit}.").format(error=exc, unit=to))

    def enable(self, *, dry_run: bool = False) -> int:
        current = self.display_manager()
        theme = self.configured()
        if theme is None:
            raise InstallError(_("o tema não está instalado; rode `install` antes. Nada foi alterado."))
        missing = [
            what
            for what, ok in (
                (_("{unit} (pacote sddm)").format(unit=SDDM_UNIT), self.has_unit(SDDM_UNIT)),
                (_("usuário {user} (pacote sddm)").format(user=SDDM_USER), self.has_user(SDDM_USER)),
                (
                    _("{path} (o SDDM do CachyOS roda no KWin)").format(path=f"/{COMPOSITOR}"),
                    self.path(COMPOSITOR).is_file(),
                ),
            )
            if not ok
        ]
        if missing:
            raise InstallError(_("falta {missing}; nada foi alterado").format(missing=", ".join(missing)))
        if current == SDDM_UNIT:
            self._say(_("O SDDM já é o gerenciador de login."))
            return 0
        if current is None or UNIT_NAME.fullmatch(current) is None:
            raise InstallError(
                _("display-manager.service não aponta para um gerenciador ({unit!r}); nada foi alterado").format(
                    unit=current
                )
            )
        self._say(
            _("Trocar o gerenciador de login: {current} -> {new} (vale no próximo boot).").format(
                current=current, new=SDDM_UNIT
            )
        )
        self._say(_("O atual fica registrado em {path}; `revert` volta a ele.").format(path=f"/{STATE}"))
        self._say(
            _(
                "Se o login gráfico falhar: Ctrl+Alt+F3, entre e rode `sudo systemctl enable --force {unit}`\n"
                "e reinicie."
            ).format(unit=current)
        )
        self._say(
            _("Antes, o tema instalado é aberto no greeter de teste ({greeter}, como usuário {user}).").format(
                greeter=GREETER, user=SDDM_USER
            )
        )
        if dry_run:
            self._say(_("Simulação: nada foi alterado."))
            return 0
        problems = self.check(self.path(theme))
        if problems:
            listed = "\n  ".join(problems)
            raise InstallError(
                _("o tema instalado não abriu sem erros no greeter; nada foi alterado:\n  {problems}").format(
                    problems=listed
                )
            )
        self._say(
            _("O tema abriu sem erros no greeter de teste ({greeter}, como usuário {user}).").format(
                greeter=GREETER, user=SDDM_USER
            )
        )
        if not self.confirm(_("Continuar?")):
            self._say(_("Cancelado: nada foi alterado."))
            return 1
        state = self.path(STATE)
        state.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(state, f"{current}\n".encode(), 0o644)
        try:
            self._switch(SDDM_UNIT, current)
        except BaseException:
            if self.display_manager() == current:
                state.unlink()
            raise
        self._say(_("Concluído: o SDDM entra no próximo boot. Para voltar: `matiz-system revert`."))
        return 0

    def revert(self, *, dry_run: bool = False) -> int:
        previous = self.recorded()
        current = self.display_manager()
        # Volta só se o ativo é o SDDM (ou nenhum, depois de uma troca interrompida); um terceiro
        # gerenciador escolhido depois à mão fica.
        switch = previous is not None and current in (SDDM_UNIT, None)
        if switch and previous is not None and not self.has_unit(previous):
            raise InstallError(
                _(
                    "{unit} não está mais instalado: voltar a ele deixaria o computador sem login gráfico. "
                    "Instale-o de novo (ou escolha outro com `systemctl enable --force`); nada foi alterado"
                ).format(unit=previous)
            )
        removals = self.installed()
        config = self.our_config()
        if not (switch or removals or config or previous):
            self._say(_("Nada a desfazer."))
            return 0
        if switch:
            self._say(
                _("Voltar o gerenciador de login: {current} -> {previous} (vale no próximo boot).").format(
                    current=current or _("nenhum"), previous=previous
                )
            )
        for folder in removals:
            self._say(_("Remover {path}").format(path=f"/{folder}"))
        if config:
            self._say(_("Remover {path}").format(path=f"/{CONFIG}"))
        if dry_run:
            self._say(_("Simulação: nada foi alterado."))
            return 0
        if not self.confirm(_("Continuar?")):
            self._say(_("Cancelado: nada foi alterado."))
            return 1
        if switch:
            assert previous is not None
            self._switch(previous, SDDM_UNIT if current == SDDM_UNIT else None)
        if previous is not None:
            self.path(STATE).unlink()
        for folder in removals:
            shutil.rmtree(self.path(folder))
        if config:
            self.path(CONFIG).unlink()
        self._say(_("Concluído: tela de login anterior restaurada."))
        return 0

    def status_data(self) -> dict[str, object]:
        """O mesmo que `status`, para programas (o editor): só leitura, sem root."""
        try:
            previous, problem = self.recorded(), ""
        except InstallError as exc:
            previous, problem = None, str(exc)
        return {
            "display_manager": self.display_manager(),
            "theme": self.configured() is not None,
            "cursors": any(folder.parent == ICONS_ROOT for folder in self.installed()),
            "config": self.our_config(),
            "installed": [str(folder) for folder in self.installed()],
            "overridden": self._overridden(),
            "previous": previous,
            "problem": problem,
        }

    def status(self) -> int:
        self._say(_("Gerenciador de login: {unit}").format(unit=self.display_manager() or _("nenhum")))
        installed = self.installed()
        for folder in installed:
            if folder.parent == THEMES_ROOT:
                self._say(_("Tema {path}: instalado").format(path=f"/{folder}"))
            else:
                self._say(_("Cursores {path}: instalados").format(path=f"/{folder}"))
        if not installed:
            self._say(_("Tema e cursores: não instalados"))
        configured = self.configured()
        if configured:
            state = _("presente, tema {theme}").format(theme=configured.name)
        else:
            state = _("presente") if self.our_config() else _("ausente")
        self._say(_("Configuração {path}: {state}").format(path=f"/{CONFIG}", state=state))
        if self._overridden():
            self._say(
                _("Aviso: {config} escolhe outro tema (Current=) e vence o deste script.").format(
                    config=f"/{MAIN_CONFIG}"
                )
            )
        try:
            recorded = self.recorded()
        except InstallError as exc:
            self._say(_("Aviso: {error}").format(error=exc))
            return 1
        if recorded:
            self._say(_("Gerenciador anterior registrado: {unit}").format(unit=recorded))
        return 0


def parser() -> argparse.ArgumentParser:
    repo = Path(__file__).resolve().parents[2]
    main = argparse.ArgumentParser(prog="matiz-system", description=_("Tela de login do SDDM no sistema (root)."))
    main.add_argument(
        "--build", type=Path, default=repo / "build", help=_("pasta do build (padrão: build/ do repositório)")
    )
    main.add_argument("--root", type=Path, default=Path("/"), help=argparse.SUPPRESS)
    commands = main.add_subparsers(dest="command", required=True)
    install = commands.add_parser("install", help=_("instala o tema do SDDM e os cursores (não troca o login)"))
    install.add_argument("--mode", choices=MODES, required=True)
    install.add_argument(
        "--theme", default=DEFAULT_THEME, help=_("tema do build (padrão: {theme})").format(theme=DEFAULT_THEME)
    )
    enable = commands.add_parser("enable", help=_("troca o gerenciador de login pelo SDDM no próximo boot"))
    revert = commands.add_parser("revert", help=_("volta ao gerenciador anterior e remove o tema"))
    status = commands.add_parser("status", help=_("mostra o que está instalado"))
    status.add_argument("--json", action="store_true", help=_("em JSON, para programas"))
    for sub in (install, enable, revert):
        sub.add_argument("--dry-run", action="store_true", help=_("mostra o plano e não altera nada"))
        sub.add_argument("--yes", "-y", action="store_true", help=_("não pede confirmação"))
    return main


def main(
    argv: Sequence[str] | None = None,
    *,
    out: TextIO = sys.stdout,
    run: Runner = run_command,
    check: ThemeCheck = check_theme,
) -> int:
    args = parser().parse_args(argv)
    if args.root == Path("/") and os.geteuid() != 0 and not getattr(args, "dry_run", True):
        message = _("Erro: rode como root (pkexec scripts/matiz-system ...); para ver o plano, use --dry-run.")
        print(message, file=sys.stderr)
        return 1

    def ask(question: str) -> bool:
        if getattr(args, "yes", False):
            return True
        if not sys.stdin.isatty():
            raise InstallError(_("sem terminal para confirmar; use --yes"))
        return input(f"{question} {_('[s/N]')} ").strip().lower() in YES_ANSWERS

    theme = getattr(args, "theme", DEFAULT_THEME)
    if SLUG.fullmatch(theme) is None:
        print(_("Erro: nome de tema inválido: {name!r}").format(name=theme), file=sys.stderr)
        return 2
    system = System(args.root, args.build.resolve(), out, run, ask, check, theme)
    # O que vai para /usr/share precisa ser legível pelo usuário sddm, qualquer que seja o umask de quem chamou.
    previous_umask = os.umask(0o022)
    try:
        if args.command == "install":
            return system.install(args.mode, dry_run=args.dry_run)
        if args.command == "enable":
            return system.enable(dry_run=args.dry_run)
        if args.command == "revert":
            return system.revert(dry_run=args.dry_run)
        if args.json:
            data = system.status_data()
            out.write(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
            return 1 if data["problem"] else 0
        return system.status()
    except InstallError as exc:
        print(_("Erro: {error}").format(error=exc), file=sys.stderr)
        return 1
    finally:
        os.umask(previous_umask)


if __name__ == "__main__":
    sys.exit(main())
