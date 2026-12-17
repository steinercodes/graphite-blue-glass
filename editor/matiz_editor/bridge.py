"""Ponte entre a sessão (`session.py`) e a interface QML. Só apresenta e encaminha ações."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from matiz.errors import MatizError, ValidationError
from matiz.i18n import N_, _, translate
from matiz.themes import available, theme_data
from matiz.tokens import parse_tokens
from matiz_editor import actions, appearance
from matiz_editor.session import GLASS_LEVEL, Field, Report, Session, write_build

# Seções na ordem da barra lateral. `modes` aparece só como o controle do Glass. Os títulos são
# traduzidos ao ir para a QML.
SECTIONS = (
    ("palette", N_("Paleta")),
    ("color", N_("Papéis de cor")),
    ("geometry", N_("Geometria")),
    ("typography", N_("Tipografia")),
    ("effects", N_("Efeitos")),
    ("decoration", N_("Decoração das janelas")),
    ("dolphin", N_("Dolphin")),
    ("layout", N_("Layout da área de trabalho")),
    ("terminal", N_("Terminal")),
    ("ansi", N_("Cores ANSI")),
)
SEPARATOR = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
PREVIEW_OPACITY = ("window", "view", "header", "sidebar", "panel", "popup", "tooltip", "terminal")


class Translator(QObject):
    """O objeto `i18n` da QML: `i18n.t("texto %1").arg(valor)`, no idioma do sistema (ADR 0019)."""

    @Slot(str, result=str)
    def t(self, text: str) -> str:
        return translate(text)


def _plain(value: Any) -> Any:
    """Valor do token como a QML recebe: listas viram texto com um item por linha."""
    return "\n".join(value) if isinstance(value, list) else value


def _theme_list(themes_dir: Path) -> list[dict[str, str]]:
    """Nome de cada tema; um tema inválido continua na lista, marcado, e abri-lo mostra o erro."""
    result = []
    for slug in available(themes_dir):
        try:
            name = parse_tokens(theme_data(themes_dir, slug)).name
        except ValidationError:
            name = _("{theme} (inválido)").format(theme=slug)
        result.append({"slug": slug, "name": name})
    return result


def _apply_label(item: actions.Item, applied: bool, other_theme: bool = False) -> str:
    if not applied:
        return _(item.apply_label)
    if item.key in {"theme", "login-theme"}:
        # Instalado, mas outro tema: o botão troca de tema.
        return _("Trocar") if other_theme else _("Atualizar")
    return _("Reaplicar")


class EditorBridge(QObject):
    changed = Signal()
    message = Signal(str, bool)  # texto, é erro?
    busyChanged = Signal()
    statusChanged = Signal()
    logChanged = Signal()
    # Plano de uma ação, para a janela de confirmação: (título, plano, vai pedir a senha?).
    planReady = Signal(str, str, bool)
    # Outro tema aberto: as páginas recarregam a lista de tokens (um tema derivado pode ter outras cores).
    themeSwitched = Signal()
    # Trabalho em segundo plano terminado: a função roda na thread da interface.
    _finished = Signal(object)

    def __init__(
        self,
        session: Session,
        src_dir: Path,
        build_dir: Path,
        repo_root: Path,
        runner: actions.Runner = actions.run_process,
        overrides_for: Callable[[str], Path] | None = None,
    ) -> None:
        super().__init__()
        self._session = session
        # Sobreposição de cada tema; None quando o arquivo foi indicado à mão (--overrides): um tema só.
        self._overrides_for = overrides_for
        self._src_dir, self._build_dir, self._repo_root = src_dir, build_dir, repo_root
        self._runner = runner
        self._report: Report = session.report()
        self._busy = False
        self._finished.connect(self._deliver)
        # Sobreposição de que o build atual foi gerado; None = nenhum build desta sessão.
        self._built_for: str | None = None
        self._pending: tuple[actions.Command, str] | None = None
        self._install_status: dict[str, Any] | None = None
        self._system_status: dict[str, Any] | None = None
        self._status_error = ""
        self._log = ""
        self._themes = _theme_list(session.themes_dir)
        self._accent_cache: tuple[str, list[dict[str, str]]] | None = None

    # --- Tema -------------------------------------------------------------------

    @Property(str, notify=changed)
    def theme(self) -> str:
        return self._session.theme

    @Property(str, notify=changed)
    def themeName(self) -> str:
        return self._session.theme_name

    @Property(list, constant=True)
    def themes(self) -> list[dict[str, str]]:
        """Os temas de themes/, para a escolha no topo da janela (lidos uma vez, ao abrir)."""
        return self._themes

    @Property(bool, notify=busyChanged)
    def canSwitchTheme(self) -> bool:
        return self._overrides_for is not None and not self._busy

    @Slot(str, result=bool)
    def selectTheme(self, slug: str) -> bool:
        """Abre outro tema, com a sobreposição dele. Recusa com alterações não salvas: elas se perderiam."""
        if slug == self._session.theme:
            return True
        if self._overrides_for is None:
            self.message.emit(
                _("O arquivo de sobreposição foi indicado com {option}: ele vale para um tema só.").format(
                    option="--overrides"
                ),
                True,
            )
            return False
        if self._busy:
            self.message.emit(_("Aguarde a tarefa em andamento terminar."), True)
            return False
        if self._session.dirty:
            self.message.emit(_("Salve ou desfaça as alterações antes de abrir outro tema."), True)
            return False
        try:
            session = Session(self._session.themes_dir, slug, self._overrides_for(slug))
        except MatizError as exc:
            self.message.emit(str(exc), True)
            return False
        self._session = session
        self._built_for = None
        self._pending = None
        self._refresh()
        self.statusChanged.emit()
        self.themeSwitched.emit()
        self.message.emit(_("Tema {name} aberto.").format(name=session.theme_name), False)
        return True

    # --- Estado -------------------------------------------------------------------

    def _refresh(self) -> None:
        self._report = self._session.report()
        self.changed.emit()

    def _issue_for(self, path: str) -> str:
        found = [issue.message for issue in self._report.issues if issue.where in {path, f"overrides.{path}"}]
        return "; ".join(found)

    def _field(self, field: Field) -> dict[str, Any]:
        tokens = self._report.tokens
        resolved = tokens.colors[field.path].hex if tokens is not None and field.path in tokens.colors else ""
        return {
            "path": field.path,
            "label": field.path.split(".", 1)[1].replace(".", SEPARATOR).replace("_", " "),
            "kind": field.spec.kind,
            "value": _plain(field.value),
            "defaultValue": _plain(field.default),
            "changed": field.changed,
            "options": list(field.spec.options),
            "minimum": field.spec.minimum if field.spec.minimum is not None else 0,
            "maximum": field.spec.maximum if field.spec.maximum is not None else 0,
            "resolved": resolved,
            "issue": self._issue_for(field.path),
        }

    @Property(list, notify=changed)
    def sections(self) -> list[dict[str, Any]]:
        fields = self._session.fields()
        result = []
        for key, title in SECTIONS:
            own = [f for f in fields if f.section == key]
            result.append({"key": key, "title": _(title), "count": len(own), "changed": sum(f.changed for f in own)})
        return result

    @Slot(str, result="QStringList")
    def paths(self, section: str) -> list[str]:
        """Caminhos de uma seção; a lista só muda com a página, não a cada edição."""
        return [f.path for f in self._session.fields() if f.section == section]

    @Slot(str, result="QVariantMap")
    def field(self, path: str) -> dict[str, Any]:
        return next(self._field(f) for f in self._session.fields() if f.path == path)

    @Property(bool, notify=changed)
    def canUndo(self) -> bool:
        return self._session.can_undo

    @Property(bool, notify=changed)
    def canRedo(self) -> bool:
        return self._session.can_redo

    @Property(bool, notify=changed)
    def dirty(self) -> bool:
        return self._session.dirty

    @Property(bool, notify=changed)
    def valid(self) -> bool:
        return self._report.valid

    @Property(bool, constant=True)
    def readOnly(self) -> bool:
        return self._session.read_only

    @Property(str, constant=True)
    def readOnlyReason(self) -> str:
        return self._session.read_only_reason or ""

    @Property(str, constant=True)
    def overridesPath(self) -> str:
        return str(self._session.overrides_path)

    @Property(list, notify=changed)
    def issues(self) -> list[str]:
        return [str(issue) for issue in self._report.issues]

    @Property(list, notify=changed)
    def checks(self) -> list[dict[str, Any]]:
        return [
            {
                # O rótulo vem da regra de contraste do tema; o extrator o leva aos catálogos.
                "label": _(c.label),
                "mode": c.mode,
                "ratio": round(c.ratio, 2),
                "minimum": c.minimum,
                "passed": c.passed,
                "grade": c.grade,  # comparado na QML ("AA"); gradeLabel é o que aparece
                "gradeLabel": _(c.grade),
                "foreground": c.foreground,
                "background": c.background,
            }
            # Falhas primeiro, para que apareçam sem rolar a página.
            for c in sorted(self._report.checks, key=lambda c: c.passed)
        ]

    @Property(list, notify=changed)
    def changes(self) -> list[dict[str, Any]]:
        return [
            {"path": c.path, "saved": str(_plain(c.saved)), "edited": str(_plain(c.edited))}
            for c in self._session.changes()
        ]

    @Property(float, notify=changed)
    def glassLevel(self) -> float:
        return float(self._session.value(GLASS_LEVEL))

    @Property(list, notify=changed)
    def glassRange(self) -> list[float]:
        """[mínimo, máximo legível]; vazio se a edição atual é inválida."""
        found = self._session.glass_range(self._report)
        return list(found) if found is not None else []

    @Property(dict, notify=changed)
    def preview(self) -> dict[str, Any]:
        """Cores resolvidas e opacidades por modo, para a prévia. Vazio se a edição é inválida."""
        tokens = self._report.tokens
        if tokens is None:
            return {}
        colors = {path.replace(".", "_"): color.hex for path, color in tokens.colors.items()}
        opacity = {
            mode: {key: tokens.modes[mode].opacity[key] for key in PREVIEW_OPACITY} for mode in ("glass", "solid")
        }
        values = {path.replace(".", "_"): value for path, value in tokens.values.items() if not isinstance(value, list)}
        return {"colors": colors, "opacity": opacity, "values": values}

    # --- Ações --------------------------------------------------------------------

    def _run(self, action: Any) -> bool:
        try:
            action()
        except MatizError as exc:
            self.message.emit(str(exc), True)
            return False
        finally:
            self._refresh()
        return True

    @Slot(str, "QVariant", bool)
    def setValue(self, path: str, value: Any, merge: bool) -> None:
        kind = next(f.spec.kind for f in self._session.fields() if f.path == path)
        converted: Any
        if kind == "int":
            converted = round(float(value))
        elif kind == "number":
            converted = round(float(value), 3)
        elif kind == "bool":
            converted = bool(value)
        elif kind == "list":
            converted = [line.strip() for line in str(value).splitlines() if line.strip()]
        else:
            converted = str(value)
        self._run(lambda: self._session.set(path, converted, merge=merge))

    # --- Aparência (Configurações do Matiz, ADR 0020) ------------------------------

    @Property(str, notify=changed)
    def accent(self) -> str:
        """A cor da paleta usada como destaque; "" se ela foi editada à mão."""
        return appearance.current_accent(self._session) or ""

    @Property(list, notify=changed)
    def accentChoices(self) -> list[dict[str, str]]:
        """As cores da paleta que podem ser o destaque sem quebrar o contraste. Guardadas por edição sem o
        nível do Glass: arrastar o controle do Glass não refaz as contas a cada passo (a escolha ainda é
        conferida em `setAccent`)."""
        tokens = self._report.tokens
        if tokens is None:
            return []
        overrides = {k: v for k, v in self._session.overrides_flat().items() if k != GLASS_LEVEL}
        key = json.dumps({"theme": self._session.theme, "overrides": overrides}, sort_keys=True)
        if self._accent_cache is None or self._accent_cache[0] != key:
            choices = appearance.usable_accents(self._session, appearance.accent_choices(tokens))
            self._accent_cache = (key, choices)
        return self._accent_cache[1]

    @Slot(str, result=bool)
    def setAccent(self, name: str) -> bool:
        """Troca a cor de destaque numa edição só; uma cor que quebre o contraste é recusada e desfeita."""
        try:
            changes = appearance.accent_changes(self._session, name)
            self._session.set_many(changes)
        except MatizError as exc:
            self.message.emit(str(exc), True)
            return False
        report = self._session.report()
        if not report.valid:
            self._session.drop_last()
            self._refresh()
            problems = " · ".join(issue.message for issue in report.issues[:2])
            self.message.emit(_("Essa cor deixaria textos ilegíveis: {problems}").format(problems=problems), True)
            return False
        self._refresh()
        return True

    @Slot(str)
    def reset(self, path: str) -> None:
        self._run(lambda: self._session.reset(path))

    @Slot()
    def resetAll(self) -> None:
        self._run(lambda: self._session.reset())

    @Slot()
    def undo(self) -> None:
        self._run(self._session.undo)

    @Slot()
    def redo(self) -> None:
        self._run(self._session.redo)

    @Slot(result=bool)
    def save(self) -> bool:
        def action() -> None:
            backup = self._session.save()
            path = self._session.overrides_path
            if backup:
                text = _("Salvo em {path}; versão anterior em {backup}.").format(path=path, backup=backup)
            else:
                text = _("Salvo em {path}.").format(path=path)
            self.message.emit(text, False)

        return self._run(action)

    # --- Trabalho em segundo plano ------------------------------------------------

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        """Gerando ou aplicando: os botões que começam outro trabalho ficam desligados."""
        return self._busy

    def _start(self, note: str, work: Callable[[], Callable[[], None]]) -> bool:
        """Roda `work` numa thread; a função que ela devolve roda na thread da interface.

        Um erro esperado (MatizError) vira mensagem; um inesperado também vai para a tela, com o tipo,
        e segue para o log do Python em vez de sumir na thread.
        """
        if self._busy:
            return False
        self._busy = True
        self.busyChanged.emit()
        self.message.emit(note, False)

        def run() -> None:
            try:
                then = work()
            except MatizError as exc:
                text = str(exc)
                self._finished.emit(lambda: self.message.emit(text, True))
                return
            except BaseException as exc:
                text = _("Erro inesperado: {kind}: {error}").format(kind=type(exc).__name__, error=exc)
                self._finished.emit(lambda: self.message.emit(text, True))
                raise
            self._finished.emit(then)

        threading.Thread(target=run, name="matiz-editor", daemon=True).start()
        return True

    @Slot(object)
    def _deliver(self, then: Callable[[], None]) -> None:
        self._busy = False
        self.busyChanged.emit()
        then()

    def _snapshot(self) -> str:
        """A edição que um build ou um plano representa: o tema e a sobreposição."""
        return json.dumps({"theme": self._session.theme, "overrides": self._session.overrides()}, sort_keys=True)

    def _build_job(self) -> Callable[[], tuple[str, int]]:
        """Prepara (na thread da interface) o build da edição atual; a função devolvida o grava."""
        tokens = self._session.build_tokens()
        snapshot, theme = self._snapshot(), self._session.theme

        def write() -> tuple[str, int]:
            return snapshot, len(write_build(theme, tokens, self._src_dir, self._build_dir, self._repo_root))

        return write

    @Slot(result=bool)
    def build(self) -> bool:
        """Gera o tema da edição atual em `--build`, em segundo plano; devolve se começou."""
        try:
            write = self._build_job()
        except MatizError as exc:
            self.message.emit(str(exc), True)
            return False

        def work() -> Callable[[], None]:
            snapshot, count = write()

            def then() -> None:
                self._built_for = snapshot
                self.message.emit(
                    _("{count} arquivo(s) atualizado(s) em {folder}. Para usar no desktop: página Aplicar.").format(
                        count=count, folder=self._build_dir
                    ),
                    False,
                )

            return then

        return self._start(_("Gerando o tema (cursores e papel de parede levam alguns segundos)…"), work)

    # --- Aplicar no desktop -----------------------------------------------------------

    @Property(str, constant=True)
    def buildDir(self) -> str:
        return str(self._build_dir)

    @Property(list, notify=statusChanged)
    def items(self) -> list[dict[str, Any]]:
        """As partes do tema na página Aplicar, com o estado lido dos dois instaladores."""
        installed = bool(self._install_status and self._install_status["installed"])
        # As partes da pasta pessoal vêm do tema instalado; com outro tema aberto, o build não as tem.
        same = installed and self._install_status is not None and self._install_status["theme"] == self._session.theme
        other = {"theme": installed and not same, "login-theme": self._other_login_theme()}
        result = []
        for item in actions.ITEMS:
            state = actions.applied(item, self._install_status, self._system_status)
            needs_theme = actions.follows_installed_theme(item)
            result.append(
                {
                    "key": item.key,
                    "title": _(item.title),
                    "summary": _(item.summary),
                    "system": item.tool == actions.SYSTEM,
                    "applied": state is True,
                    "known": state is not None,
                    "applyLabel": _apply_label(item, state is True, other.get(item.key, False)),
                    "revertLabel": _(item.revert_label),
                    # Trocar para o SDDM de novo não faz nada; as outras partes podem ser reaplicadas.
                    "canApply": (not needs_theme or same) and not (item.key == "login-manager" and state),
                    "canRevert": item.revert is not None and state is True,
                }
            )
        return result

    def _other_login_theme(self) -> bool:
        """A tela de login tem pastas do Matiz, mas nenhuma do tema aberto (pelo id dele)."""
        installed = self._system_status.get("installed") if self._system_status else None
        tokens = self._report.tokens
        if not isinstance(installed, list) or not installed or tokens is None:
            return False
        return not any(str(path).rstrip("/").endswith(f"/themes/{tokens.id}") for path in installed)

    @Property(str, notify=statusChanged)
    def installedTheme(self) -> str:
        """O tema instalado na pasta pessoal: a pasta dele, "" se nenhum, "?" se for o de antes dos temas."""
        if not self._install_status or not self._install_status["installed"]:
            return ""
        theme = self._install_status["theme"]
        return theme if isinstance(theme, str) and theme else "?"

    @Property(str, notify=statusChanged)
    def installedMode(self) -> str:
        mode = self._install_status["mode"] if self._install_status else None
        return mode if isinstance(mode, str) else ""

    @Property(str, notify=statusChanged)
    def loginStatus(self) -> str:
        """Uma linha sobre a tela de login do sistema."""
        data = self._system_status
        if data is None:
            return ""
        manager = data["display_manager"] or _("nenhum")
        # Afirmações independentes, separadas por "; ".
        parts = [_("Gerenciador de login: {manager}").format(manager=manager)]
        if data["previous"]:
            parts.append(_("anterior registrado: {previous}").format(previous=data["previous"]))
        if data["overridden"]:
            parts.append(_("{file} escolhe outro tema e vence").format(file="/etc/sddm.conf"))
        if data["problem"]:
            parts.append(str(data["problem"]))
        return "; ".join(parts)

    @Property(str, notify=statusChanged)
    def statusError(self) -> str:
        return self._status_error

    @Property(str, notify=logChanged)
    def log(self) -> str:
        """Saída completa do último comando, para quem quiser ver os detalhes."""
        return self._log

    def _set_log(self, text: str) -> None:
        self._log = text
        self.logChanged.emit()

    def _read_status(self) -> tuple[dict[str, Any], dict[str, Any] | None, str]:
        """Os dois `status --json` (só leitura, sem root). O do sistema pode faltar sem impedir o resto."""
        code, out = self._runner(actions.status_argv(actions.INSTALLER, self._repo_root, self._build_dir), 60)
        if code != 0:
            message = _("{command} falhou ({code}): {output}")
            raise actions.ActionError(message.format(command="matiz-install status", code=code, output=out.strip()))
        install = actions.parse_install_status(out)
        code, out = self._runner(actions.status_argv(actions.SYSTEM, self._repo_root, self._build_dir), 60)
        try:
            system = actions.parse_system_status(out)
        except actions.ActionError as exc:
            return install, None, _("Tela de login: estado não lido ({error})").format(error=exc)
        return install, system, ""

    def _show_status(self, found: tuple[dict[str, Any], dict[str, Any] | None, str]) -> None:
        self._install_status, self._system_status, self._status_error = found
        self.statusChanged.emit()

    @Slot(result=bool)
    def refreshStatus(self) -> bool:
        def work() -> Callable[[], None]:
            found = self._read_status()

            def then() -> None:
                self._show_status(found)
                self.message.emit(_("Estado atualizado."), False)

            return then

        return self._start(_("Lendo o estado da instalação…"), work)

    def _can_act(self) -> str:
        """Motivo para não aplicar agora; vazio quando pode."""
        if self._session.read_only:
            return _("O arquivo de sobreposição está somente leitura; nada pode ser aplicado.")
        if not self._report.valid:
            return _("A edição atual tem problemas; corrija-os antes de aplicar.")
        if self._session.dirty:
            return _("Salve as alterações antes de aplicar: o que vai para o desktop é o que está gravado.")
        return ""

    @Slot(str, str, str, result=bool)
    def prepare(self, key: str, action: str, mode: str) -> bool:
        """Gera o tema, se preciso, e roda a ação em simulação; o plano chega por `planReady`."""
        self._pending = None
        reason = self._can_act()
        if reason:
            self.message.emit(reason, True)
            return False
        try:
            command = actions.command_for(key, action, mode, self._session.theme)
            write = None if self._built_for == self._snapshot() and self._build_dir.is_dir() else self._build_job()
        except MatizError as exc:
            self.message.emit(str(exc), True)
            return False
        snapshot = self._snapshot()

        def work() -> Callable[[], None]:
            if write is not None:
                write()
            code, out = self._runner(actions.argv(command, self._repo_root, self._build_dir, dry_run=True), 120)
            text, error = actions.outcome(command, code, out, dry_run=True)

            def then() -> None:
                self._built_for = snapshot
                self._set_log(out)
                if error:
                    self.message.emit(text, True)
                    return
                self._pending = (command, snapshot)
                self.message.emit(_("{action}: confira o plano.").format(action=command.title), False)
                self.planReady.emit(command.title, text, command.needs_password)

            return then

        note = _("Gerando o tema e montando o plano…") if write is not None else _("Montando o plano…")
        return self._start(note, work)

    @Slot(result=bool)
    def confirm(self) -> bool:
        """Roda a ação do último plano. Se a edição mudou desde o plano, recusa: o plano seria outro."""
        pending, self._pending = self._pending, None
        if pending is None:
            self.message.emit(_("Não há plano para confirmar."), True)
            return False
        command, snapshot = pending
        reason = self._can_act()
        if not reason and snapshot != self._snapshot():
            reason = _("A edição mudou desde o plano; peça o plano de novo.")
        if reason:
            self.message.emit(reason, True)
            return False
        timeout = None if command.needs_password else actions.TIMEOUT

        def work() -> Callable[[], None]:
            code, out = self._runner(actions.argv(command, self._repo_root, self._build_dir, dry_run=False), timeout)
            text, error = actions.outcome(command, code, out, dry_run=False)
            try:
                found: tuple[dict[str, Any], dict[str, Any] | None, str] | None = self._read_status()
            except MatizError as exc:
                found, problem = None, str(exc)
            else:
                problem = ""

            def then() -> None:
                self._set_log(out)
                if found is not None:
                    self._show_status(found)
                self.message.emit(text + (f" ({problem})" if problem else ""), error or bool(problem))

            return then

        note = _("Aguardando a senha de administrador…") if command.needs_password else f"{command.title}…"
        return self._start(note, work)

    @Slot()
    def cancelPlan(self) -> None:
        if self._pending is not None:
            self._pending = None
            self.message.emit(_("Cancelado: nada foi alterado."), False)
