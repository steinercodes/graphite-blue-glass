"""Papel de parede e cursores (etapa 7): pacote gerado, `wallpaper`/`cursors` apply e revert, scripts do Plasma."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from gbg import build
from gbg.tokens import parse_tokens
from gbg_install import identity
from gbg_install.artifacts import component_of
from gbg_install.errors import InstallError
from gbg_install.state import load_state, save_state
from tests.conftest import SRC_DIR
from tests.test_installer import Harness

PACKAGE = "wallpapers/GraphiteBlue"
CURSORS = "home/.icons/GraphiteBlue-cursors"  # no build; instalado em ~/.icons/GraphiteBlue-cursors
NEXT = "file:///usr/share/wallpapers/Next/"
QML = next((path for path in (shutil.which("qml6"), "/usr/lib/qt6/bin/qml") if path and Path(path).exists()), None)


@pytest.fixture
def h(user_env: dict[str, str], built: Path) -> Harness:
    harness = Harness(user_env, built)
    assert harness.installer.install("glass", None) == 0
    return harness


def image_uri(h: Harness) -> str:
    return h.data(PACKAGE).as_uri()


# --- Pacote gerado ---------------------------------------------------------------


def test_wallpaper_package_is_a_plasma_image_package(token_data: dict[str, Any]) -> None:
    files = build.plan(parse_tokens(token_data), SRC_DIR).files
    metadata = json.loads(files[f"glass/{PACKAGE}/metadata.json"])
    assert metadata["KPackageStructure"] == "Wallpaper/Images"
    assert metadata["KPlugin"]["Id"] == "GraphiteBlue"
    images = [p for p in files if p.startswith(f"glass/{PACKAGE}/contents/images/")]
    assert images == [f"glass/{PACKAGE}/contents/images/2560x1080.svg"]
    svg = files[images[0]]
    # O Plasma escolhe a imagem pelo tamanho no nome: ele precisa ser o do desenho.
    root = ET.fromstring(svg)
    assert root.get("viewBox") == "0 0 2560 1080"
    assert (root.get("width"), root.get("height")) == ("2560", "1080")
    assert svg == files[f"solid/{PACKAGE}/contents/images/2560x1080.svg"], "igual nos dois modos"


def test_wallpaper_colors_come_from_the_palette(token_data: dict[str, Any]) -> None:
    path = f"glass/{PACKAGE}/contents/images/2560x1080.svg"
    svg = build.plan(parse_tokens(token_data), SRC_DIR).files[path].decode()
    palette = {value.upper() for value in token_data["palette"].values()}
    used = {match.upper() for match in re.findall(r"#[0-9A-Fa-f]{6}\b", svg)}
    assert used, "o desenho não tem cores"
    assert used <= palette, f"cores fora da paleta: {sorted(used - palette)}"
    # Trocar uma cor da paleta muda o desenho.
    token_data["palette"]["violet"] = "#FF8800"
    changed = build.plan(parse_tokens(token_data), SRC_DIR).files[path].decode()
    assert "#FF8800" in changed.upper() and changed != svg


def test_paths_belong_to_their_components() -> None:
    found = component_of(f"{PACKAGE}/contents/images/2560x1080.svg")
    assert found is not None and found.id == "wallpaper"
    found = component_of(f"{CURSORS}/cursors_scalable/default/default.svg")
    assert found is not None and found.id == "cursors"
    found = component_of("icons/GraphiteBlue/places/scalable/folder.svg")
    assert found is not None and found.id == "icons"


# --- wallpaper apply / revert ----------------------------------------------------


def test_wallpaper_apply_and_revert_return_every_desktop(h: Harness) -> None:
    lock = identity.LOCKSCREEN_KEY
    assert h.installer.wallpaper_apply() == 0
    assert h.runner.desktops == {
        1: {"plugin": "org.kde.image", "image": image_uri(h)},
        7: {"plugin": "org.kde.image", "image": image_uri(h)},
    }
    assert h.runner.value(*lock) == image_uri(h)
    state = load_state(h.roots)
    assert state is not None and state.wallpaper == {
        "desktop/1/plugin": "org.kde.image",
        "desktop/1/image": NEXT,
        "desktop/7/plugin": "org.kde.color",
        "desktop/7/image": None,
        identity.LOCKSCREEN_ENTRY: None,
    }
    assert h.installer.wallpaper_revert() == 0
    assert h.runner.desktops == {
        1: {"plugin": "org.kde.image", "image": NEXT},
        7: {"plugin": "org.kde.color", "image": ""},
    }
    assert h.runner.value(*lock) is None, "a chave que não existia volta a não existir"
    state = load_state(h.roots)
    assert state is not None and state.wallpaper is None


def test_second_apply_keeps_the_first_return_point_and_adds_new_desktops(h: Harness) -> None:
    h.runner._set(*identity.LOCKSCREEN_KEY, "file:///minha/foto.png")
    assert h.installer.wallpaper_apply() == 0
    h.runner.desktops[9] = {"plugin": "org.kde.potd", "image": ""}  # uma tela nova
    assert h.installer.wallpaper_apply() == 0
    state = load_state(h.roots)
    assert state is not None and state.wallpaper is not None
    assert state.wallpaper["desktop/1/image"] == NEXT, "o segundo apply não troca o ponto de retorno"
    assert state.wallpaper["desktop/9/plugin"] == "org.kde.potd"
    assert h.installer.wallpaper_revert() == 0
    assert h.runner.desktops[9] == {"plugin": "org.kde.potd", "image": ""}
    assert h.runner.value(*identity.LOCKSCREEN_KEY) == "file:///minha/foto.png"


def test_wallpaper_dry_run_and_cancel_change_nothing(h: Harness) -> None:
    before, desktops = h.home(), dict(h.runner.desktops)
    assert h.installer.wallpaper_apply(dry_run=True) == 0
    h.answers = [False]
    assert h.installer.wallpaper_apply() == 1
    assert (h.home(), h.runner.desktops) == (before, desktops)


def test_wallpaper_needs_the_component_intact(h: Harness) -> None:
    h.data(f"{PACKAGE}/contents/images/2560x1080.svg").write_text("<svg/>", encoding="utf-8")
    with pytest.raises(InstallError, match="ausente ou editado"):
        h.installer.wallpaper_apply()
    state = load_state(h.roots)
    assert state is not None
    state.components.remove("wallpaper")
    save_state(h.roots, state)
    with pytest.raises(InstallError, match="--component wallpaper"):
        h.installer.wallpaper_apply()


def test_unexpected_plasma_answer_changes_nothing(h: Harness) -> None:
    h.runner.script_output = "graphite-blue: papel de parede {quebrado\n"
    with pytest.raises(InstallError, match="resposta inesperada"):
        h.installer.wallpaper_apply()
    state = load_state(h.roots)
    assert state is not None and state.wallpaper is None
    assert h.runner.value(*identity.LOCKSCREEN_KEY) is None


def test_corrupted_wallpaper_record_is_refused_before_any_change(h: Harness) -> None:
    assert h.installer.wallpaper_apply() == 0
    state = load_state(h.roots)
    assert state is not None and state.wallpaper is not None
    state.wallpaper["desktop/1/oops"] = "x"
    save_state(h.roots, state)
    desktops = dict(h.runner.desktops)
    with pytest.raises(InstallError, match="chave inesperada"):
        h.installer.wallpaper_revert()
    with pytest.raises(InstallError, match="chave inesperada"):
        h.installer.uninstall()
    assert h.runner.desktops == desktops


# --- cursors apply / revert ------------------------------------------------------


def test_cursors_apply_and_revert_without_a_previous_key(h: Harness) -> None:
    key = identity.CURSOR_KEY
    assert h.installer.cursors_apply() == 0
    assert h.runner.value(*key) == "GraphiteBlue-cursors"
    assert ["plasma-apply-cursortheme", "GraphiteBlue-cursors"] in h.runner.calls
    assert h.installer.cursors_revert() == 0
    assert h.runner.value(*key) is None, "sem a chave, como antes (o padrão é o Breeze)"
    assert ["plasma-apply-cursortheme", "breeze_cursors"] in h.runner.calls


def test_cursors_revert_returns_the_chosen_theme(h: Harness) -> None:
    h.runner._set(*identity.CURSOR_KEY, "Breeze_Light")
    assert h.installer.cursors_apply() == 0
    assert h.installer.cursors_apply() == 0, "repetir não muda o ponto de retorno"
    assert h.installer.cursors_revert() == 0
    assert h.runner.value(*identity.CURSOR_KEY) == "Breeze_Light"


def test_cursor_theme_is_installed_where_plasma_looks(h: Harness) -> None:
    theme = h.roots.home / ".icons/GraphiteBlue-cursors"
    assert (theme / "cursors/left_ptr").is_file() and (theme / "index.theme").is_file()
    assert (theme / "cursors_scalable/default/metadata.json").is_file()
    assert not h.data("icons/GraphiteBlue-cursors").exists(), "fora de $XDG_DATA_HOME/icons, que o Plasma não lê"
    state = load_state(h.roots)
    assert state is not None and ".icons" in h.installer._show(next(p for p in state.files if p.startswith(CURSORS)))


def test_failed_cursor_switch_leaves_no_record(h: Harness) -> None:
    h.runner.failing.add(identity.CURSOR_TOOL)
    with pytest.raises(InstallError, match=identity.CURSOR_TOOL):
        h.installer.cursors_apply()
    state = load_state(h.roots)
    assert state is not None and state.cursors is None, "nada mudou: o status não diz que os cursores são do tema"
    h.runner.failing.discard(identity.CURSOR_TOOL)
    assert h.installer.cursors_apply() == 0


def test_cursors_need_the_tool_and_the_xcursor_files(h: Harness) -> None:
    h.runner.tools.discard(identity.CURSOR_TOOL)
    with pytest.raises(InstallError, match=identity.CURSOR_TOOL):
        h.installer.cursors_apply()
    state = load_state(h.roots)
    assert state is not None and state.cursors is None
    h.runner.tools.add(identity.CURSOR_TOOL)
    (h.roots.home / ".icons/GraphiteBlue-cursors/cursors/left_ptr").unlink()
    with pytest.raises(InstallError, match="ausente ou editado"):
        h.installer.cursors_apply()


def test_uninstall_returns_wallpaper_and_cursors(h: Harness) -> None:
    assert h.installer.wallpaper_apply() == 0
    assert h.installer.cursors_apply() == 0
    assert h.installer.uninstall() == 0
    assert h.runner.desktops[7] == {"plugin": "org.kde.color", "image": ""}
    assert h.runner.value(*identity.CURSOR_KEY) is None
    assert not h.data(PACKAGE).exists()
    assert not (h.roots.home / ".icons").exists(), "a pasta ~/.icons foi criada pelo instalador e sai junto"
    assert h.runner.calls[-1] != ["plasma-apply-cursortheme", "GraphiteBlue-cursors"]
    assert ["plasma-apply-cursortheme", "breeze_cursors"] in h.runner.calls
    state_dir = h.roots.state / "installed.json"
    assert not state_dir.exists(), "registro removido: nada ficou pendente"


def test_status_lists_wallpaper_and_cursors(h: Harness) -> None:
    assert h.installer.wallpaper_apply() == 0
    assert h.installer.cursors_apply() == 0
    h.out.truncate(0)
    assert h.installer.status() == 0
    assert "`wallpaper revert`" in h.out.getvalue() and "`cursors revert`" in h.out.getvalue()


# --- Os scripts no motor JavaScript do Qt -------------------------------------------

HARNESS = r"""
import QtQuick
QtObject {
    Component.onCompleted: {
        var state = __STATE__;
        var prints = [];
        function Desktop(id, plugin, config) {
            this.id = id; this.wallpaperPlugin = plugin; this.config = config; this.currentConfigGroup = [];
        }
        Desktop.prototype.readConfig = function (key, fallback) {
            var name = this.currentConfigGroup.concat([key]).join("/");
            return name in this.config ? this.config[name] : fallback;
        };
        Desktop.prototype.writeConfig = function (key, value) {
            this.config[this.currentConfigGroup.concat([key]).join("/")] = value;
        };
        var list = state.map(function (d) { return new Desktop(d.id, d.plugin, d.config); });
        var api = {
            desktops: function () { return list.slice(); },
            desktopById: function (id) { return list.filter(function (d) { return d.id === id; })[0] || null; },
            print: function (text) { prints.push(String(text)); }
        };
        var names = Object.keys(api);
        var error = null;
        try {
            Function.apply(null, names.concat([__SCRIPT__])).apply(null, names.map(function (n) { return api[n]; }));
        } catch (e) {
            error = String(e);
        }
        var desktops = list.map(function (d) { return {id: d.id, plugin: d.wallpaperPlugin, config: d.config}; });
        console.log("RESULT " + JSON.stringify({error: error, prints: prints, desktops: desktops}));
        Qt.quit();
    }
}
"""
GROUP = "Wallpaper/org.kde.image/General/Image"


def run_script(script: str, desktops: list[dict[str, Any]], tmp_path: Path) -> dict[str, Any]:
    assert QML is not None
    qml = tmp_path / "wallpaper.qml"
    qml.write_text(
        HARNESS.replace("__STATE__", json.dumps(desktops)).replace("__SCRIPT__", json.dumps(script)), encoding="utf-8"
    )
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen"}
    done = subprocess.run([QML, str(qml)], capture_output=True, text=True, timeout=60, env=env, check=False)
    lines = [line for line in (done.stdout + done.stderr).splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{done.stdout}\n{done.stderr}"
    result: dict[str, Any] = json.loads(lines[-1].split("RESULT ", 1)[1])
    assert result["error"] is None, result["error"]
    return result


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado: os scripts não podem ser executados")
def test_scripts_read_and_set_wallpapers_through_the_plasma_api(tmp_path: Path) -> None:
    desktops = [
        {"id": 3, "plugin": "org.kde.image", "config": {GROUP: NEXT}},
        {"id": 8, "plugin": "org.kde.color", "config": {}},
    ]
    read = run_script(identity.read_script(), desktops, tmp_path)
    found = identity.parse_read("\n".join(read["prints"]))
    assert found == [identity.Wallpaper(3, "org.kde.image", NEXT), identity.Wallpaper(8, "org.kde.color", "")]

    ours = 'file:///home/usuário com espaço/"aspas"/'
    changes = [identity.Wallpaper(3, "org.kde.image", ours), identity.Wallpaper(99, "org.kde.image", ours)]
    done = run_script(identity.set_script(changes), desktops, tmp_path)
    assert done["prints"] == [identity.WALLPAPER_DONE + "1"], "a área de trabalho 99 não existe"
    assert done["desktops"][0] == {"id": 3, "plugin": "org.kde.image", "config": {GROUP: ours}}
    assert done["desktops"][1] == desktops[1]


def test_record_parsing_refuses_half_entries() -> None:
    with pytest.raises(InstallError, match="sem plugin ou sem imagem"):
        identity.parse_record({"desktop/1/plugin": "org.kde.image"})
    with pytest.raises(InstallError, match="plugin inválido"):
        identity.parse_record({"desktop/1/plugin": "x; rm", "desktop/1/image": None})
    record = identity.parse_record(
        {"desktop/2/plugin": "org.kde.image", "desktop/2/image": None, identity.LOCKSCREEN_ENTRY: "a"}
    )
    assert record == identity.WallpaperRecord([identity.Wallpaper(2, "org.kde.image", "")], "a")
