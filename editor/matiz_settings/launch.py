"""Como as Configurações abrem (ADR 0020, etapa 5): o módulo do KDE que tem página própria abre
nela, e o app fica numa janela só. Um segundo `matiz-settings` (da barra, do lançador, do terminal)
manda o pedido à janela aberta por um soquete local na pasta de execução do usuário e sai; a janela
vai à página e vem para a frente com o token de ativação do Wayland que o `kstart` deu ao pedido.
"""

from __future__ import annotations

import json
import re
import socket
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# Os módulos do KDE com página própria no app (as páginas de sistema, etapa 4): pedir o módulo abre
# a página, que tem o módulo em "Mais opções" ou dentro dela.
MODULE_PAGES = {
    "kcm_pulseaudio": "sound",
    "kcm_networkmanagement": "network",
    "kcm_bluetooth": "bluetooth",
    "kcm_kscreen": "display",
    "kcm_nightlight": "nightlight",
    "kcm_powerdevilprofilesconfig": "power",
    "kcm_notifications": "notifications",
}
SOCKET_NAME = "matiz-settings.socket"
# Um pedido é uma linha de JSON curta; mais que isso não é do app.
MAX_REQUEST = 4096
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,128}")
# O token do xdg-activation é opaco: só texto visível, sem espaço.
_TOKEN = re.compile(r"[\x21-\x7e]{1,512}")


@dataclass(frozen=True)
class Request:
    """O que abrir: uma página do app ou da lista do KDE, ou um módulo do KDE, e o token de ativação."""

    page: str = ""
    module: str = ""
    token: str = ""


def resolve(page: str, module: str, token: str = "") -> Request:
    """O pedido da linha de comando: o módulo com página própria vira a página."""
    if module in MODULE_PAGES:
        return Request(MODULE_PAGES[module], "", token)
    return Request(page, module, token)


def encode(request: Request) -> bytes:
    return json.dumps({"page": request.page, "module": request.module, "token": request.token}).encode() + b"\n"


def _valid(value: object, pattern: re.Pattern[str]) -> bool:
    return isinstance(value, str) and (value == "" or pattern.fullmatch(value) is not None)


def decode(data: bytes) -> Request | None:
    """O pedido recebido pelo soquete; None se não for um pedido do app (o soquete é só do usuário,
    mas um texto qualquer não pode virar uma página ou um módulo)."""
    if len(data) > MAX_REQUEST:
        return None
    try:
        fields = json.loads(data.decode())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(fields, dict) or set(fields) != {"page", "module", "token"}:
        return None
    page, module, token = fields["page"], fields["module"], fields["token"]
    if not (_valid(page, _NAME) and _valid(module, _NAME) and _valid(token, _TOKEN)):
        return None
    return resolve(page, module, token)


def socket_path(env: Mapping[str, str]) -> Path | None:
    """O soquete da janela aberta; None sem pasta de execução (aí cada chamada abre uma janela)."""
    runtime = env.get("XDG_RUNTIME_DIR", "")
    if not runtime or not Path(runtime).is_absolute() or not Path(runtime).is_dir():
        return None
    return Path(runtime) / SOCKET_NAME


def hand_off(path: Path, request: Request, timeout: float = 2.0) -> bool:
    """Manda o pedido à janela aberta; False se não há janela (sem soquete, ou um soquete que
    sobrou de um app que caiu). Outro erro (a janela aberta não responde) sobe."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        try:
            client.connect(str(path))
        except (FileNotFoundError, ConnectionRefusedError):
            return False
        client.sendall(encode(request))
    return True
