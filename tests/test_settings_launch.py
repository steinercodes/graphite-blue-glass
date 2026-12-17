"""Como as Configurações abrem (ADR 0020, etapa 5): a página de cada módulo, o pedido entre a
chamada nova e a janela aberta, e o `matiz-editor` abrindo a Aparência."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from matiz_settings import launch
from tests.conftest import SRC_DIR

REPO_ROOT = SRC_DIR.parent


def test_a_module_with_its_own_page_opens_the_page() -> None:
    assert launch.resolve("", "kcm_pulseaudio", "t") == launch.Request("sound", "", "t")
    assert launch.resolve("", "kcm_networkmanagement") == launch.Request("network")
    assert launch.resolve("", "kcm_colors") == launch.Request("", "kcm_colors")
    assert launch.resolve("dock", "") == launch.Request("dock")


def test_requests_survive_the_socket() -> None:
    request = launch.Request("network", "", "kwin-1234_abc")
    assert launch.decode(launch.encode(request).rstrip(b"\n")) == request
    # O módulo com página vira a página também do lado de quem recebe.
    raw = json.dumps({"page": "", "module": "kcm_bluetooth", "token": ""}).encode()
    assert launch.decode(raw) == launch.Request("bluetooth")


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"\xff\xfe",
        b"[]",
        b'{"page": "sound"}',
        b'{"page": "sound", "module": "", "token": "", "extra": 1}',
        b'{"page": "sound; rm -rf ~", "module": "", "token": ""}',
        b'{"page": "", "module": "../kcm", "token": ""}',
        b'{"page": 3, "module": "", "token": ""}',
        b'{"page": "", "module": "", "token": "com espaco"}',
        json.dumps({"page": "a" * 200, "module": "", "token": ""}).encode(),
        json.dumps({"page": "", "module": "", "token": "x" * 5000}).encode(),
    ],
)
def test_anything_else_is_not_a_request(raw: bytes) -> None:
    assert launch.decode(raw) is None


def test_the_socket_lives_in_the_runtime_folder(tmp_path: Path) -> None:
    assert launch.socket_path({"XDG_RUNTIME_DIR": str(tmp_path)}) == tmp_path / launch.SOCKET_NAME
    assert launch.socket_path({}) is None
    assert launch.socket_path({"XDG_RUNTIME_DIR": "relativa"}) is None
    assert launch.socket_path({"XDG_RUNTIME_DIR": str(tmp_path / "nao-existe")}) is None


def listen(path: Path) -> tuple[socket.socket, list[bytes]]:
    """Um servidor de uma conexão no soquete (o lado da janela aberta, sem Qt)."""
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    server.listen(1)
    received: list[bytes] = []

    def accept() -> None:
        connection, _address = server.accept()
        with connection:
            data = b""
            while not data.endswith(b"\n"):
                chunk = connection.recv(4096)
                if not chunk:
                    break
                data += chunk
            received.append(data)

    threading.Thread(target=accept, daemon=True).start()
    return server, received


def test_hand_off_without_a_window(tmp_path: Path) -> None:
    path = tmp_path / launch.SOCKET_NAME
    assert launch.hand_off(path, launch.Request("sound")) is False
    # Um soquete que sobrou de um app que caiu: ninguém escuta.
    stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale.bind(str(path))
    stale.close()
    assert launch.hand_off(path, launch.Request("sound")) is False


def test_hand_off_reaches_the_open_window(tmp_path: Path) -> None:
    path = tmp_path / launch.SOCKET_NAME
    server, received = listen(path)
    with server:
        assert launch.hand_off(path, launch.Request("power", "", "tok")) is True
        for _ in range(100):
            if received:
                break
            threading.Event().wait(0.02)
    assert [launch.decode(line.rstrip(b"\n")) for line in received] == [launch.Request("power", "", "tok")]


def app_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": os.pathsep.join(str(REPO_ROOT / d) for d in ("generator", "scripts", "editor")),
        "HOME": str(tmp_path),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_CACHE_HOME": str(tmp_path / "cache"),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
        **extra,
    }


def test_a_second_call_hands_the_request_to_the_open_window(tmp_path: Path) -> None:
    runtime = tmp_path / "run"
    runtime.mkdir(mode=0o700)
    server, received = listen(runtime / launch.SOCKET_NAME)
    theme = REPO_ROOT / "build" / "obsidiana" / "glass" / "matiz-settings" / "theme.json"
    with server:
        done = subprocess.run(
            [sys.executable, "-m", "matiz_settings", "--theme-json", str(theme), "--module", "kcm_pulseaudio"],
            capture_output=True,
            text=True,
            timeout=60,
            env=app_env(tmp_path, XDG_RUNTIME_DIR=str(runtime), XDG_ACTIVATION_TOKEN="abc"),
            check=False,
        )
        for _ in range(100):
            if received:
                break
            threading.Event().wait(0.02)
    assert done.returncode == 0, done.stdout + done.stderr
    assert [launch.decode(line.rstrip(b"\n")) for line in received] == [launch.Request("sound", "", "abc")]


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], ["-P", "-m", "matiz_settings", "--page", "appearance"]),
        (["--theme", "brasa"], ["-P", "-m", "matiz_editor", "--theme", "brasa"]),
    ],
)
def test_matiz_editor_opens_appearance_without_arguments(tmp_path: Path, args: list[str], expected: list[str]) -> None:
    fake = tmp_path / "python"
    log = tmp_path / "args"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{log}"\n')
    fake.chmod(0o755)
    done = subprocess.run(
        [str(REPO_ROOT / "scripts" / "matiz-editor"), *args],
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "PYTHON": str(fake)},
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert log.read_text().splitlines() == expected
