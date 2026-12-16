"""Ponte entre a sessão (`session.py`) e a interface QML. Só apresenta e encaminha ações."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from gbg.errors import GbgError
from gbg_editor.session import GLASS_LEVEL, Field, Report, Session, write_build

# Seções na ordem da barra lateral. `modes` aparece só como o controle do Glass.
SECTIONS = (
    ("palette", "Paleta"),
    ("color", "Papéis de cor"),
    ("geometry", "Geometria"),
    ("typography", "Tipografia"),
    ("effects", "Efeitos"),
    ("decoration", "Decoração das janelas"),
    ("dolphin", "Dolphin"),
    ("layout", "Layout da área de trabalho"),
    ("terminal", "Terminal"),
    ("ansi", "Cores ANSI"),
)
SEPARATOR = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
PREVIEW_OPACITY = ("window", "view", "header", "sidebar", "panel", "popup", "tooltip", "terminal")


def _plain(value: Any) -> Any:
    """Valor do token como a QML recebe: listas viram texto com um item por linha."""
    return "\n".join(value) if isinstance(value, list) else value


class EditorBridge(QObject):
    changed = Signal()
    message = Signal(str, bool)  # texto, é erro?
    buildingChanged = Signal()
    # Resultado do build em segundo plano, entregue na thread da interface: (mensagem, é erro?).
    _buildDone = Signal(str, bool)

    def __init__(self, session: Session, src_dir: Path, build_dir: Path, repo_root: Path) -> None:
        super().__init__()
        self._session = session
        self._src_dir, self._build_dir, self._repo_root = src_dir, build_dir, repo_root
        self._report: Report = session.report()
        self._building = False
        self._buildDone.connect(self._finish_build)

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
            result.append({"key": key, "title": title, "count": len(own), "changed": sum(f.changed for f in own)})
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
                "label": c.label,
                "mode": c.mode,
                "ratio": round(c.ratio, 2),
                "minimum": c.minimum,
                "passed": c.passed,
                "grade": c.grade,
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
        except GbgError as exc:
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
            extra = f"; versão anterior em {backup}" if backup else ""
            self.message.emit(f"Salvo em {self._session.overrides_path}{extra}.", False)

        return self._run(action)

    @Property(bool, notify=buildingChanged)
    def building(self) -> bool:
        return self._building

    @Slot(result=bool)
    def build(self) -> bool:
        """Começa a gerar em build/, em segundo plano (leva alguns segundos); devolve se começou.

        A interface segue respondendo; o resultado chega por `message` e `building` volta a falso.
        """
        if self._building:
            return False
        try:
            tokens = self._session.build_tokens()
        except GbgError as exc:
            self.message.emit(str(exc), True)
            return False
        self._building = True
        self.buildingChanged.emit()
        self.message.emit("Gerando em build/ (cursores e papel de parede levam alguns segundos)…", False)

        def work() -> None:
            try:
                changed = write_build(tokens, self._src_dir, self._build_dir, self._repo_root)
            except GbgError as exc:
                self._buildDone.emit(str(exc), True)
                return
            except BaseException as exc:
                # Erro inesperado: vai para a tela com o tipo, em vez de sumir na thread.
                self._buildDone.emit(f"Erro inesperado ao gerar: {type(exc).__name__}: {exc}", True)
                raise
            self._buildDone.emit(
                f"{len(changed)} arquivo(s) atualizado(s) em {self._build_dir}. "
                "Para aplicar no desktop, use o instalador.",
                False,
            )

        threading.Thread(target=work, name="gbg-build", daemon=True).start()
        return True

    @Slot(str, bool)
    def _finish_build(self, text: str, error: bool) -> None:
        self._building = False
        self.buildingChanged.emit()
        self.message.emit(text, error)
