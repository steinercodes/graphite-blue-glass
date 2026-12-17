"""As páginas de sistema das Configurações usam o código das configurações rápidas da barra
(ADR 0020, etapa 4): as fontes de som, rede, Bluetooth e brilho, os ícones e as regras em JS do
widget `org.graphiteblue.controlcenter`, sem cópia. A QML do app importa a pasta `quicksettings`,
que não existe: um interceptador de URL a troca pela pasta do widget, a instalada ou a do build.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

QUICK_WIDGET = "org.graphiteblue.controlcenter"
ALIAS = "quicksettings"


def find_quick_ui(builds: Iterable[Path], data_dirs: Iterable[Path]) -> Path | None:
    """A pasta `contents/ui` do widget: a de um build do repositório, que vem junto com o código do
    app, ou a instalada (a primeira pasta de dados que a tiver)."""
    relative = Path("plasma/plasmoids") / QUICK_WIDGET / "contents/ui"
    for root in [*builds, *data_dirs]:
        if (root / relative / "SoundSource.qml").is_file():
            return root / relative
    return None


def redirect(path: Path, alias: Path, target: Path) -> Path | None:
    """O caminho de verdade de `path` se ele estiver dentro da pasta `alias`; None se não estiver."""
    if path != alias and alias not in path.parents:
        return None
    return target / path.relative_to(alias)
