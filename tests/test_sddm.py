"""Tema do SDDM: arquivos gerados, lint, fluxo de login com o SDDM simulado e o greeter real em modo de teste."""

from __future__ import annotations

import configparser
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from matiz import build
from matiz.tokens import parse_tokens
from matiz_install.artifacts import component_of
from tests.conftest import REPO_ROOT, SRC_DIR, fake_raster, solid_png

THEME = "sddm/GraphiteBlue"
QML = next((path for path in (shutil.which("qml6"), "/usr/lib/qt6/bin/qml") if path and Path(path).exists()), None)
QMLLINT_CANDIDATES = (shutil.which("qmllint6"), shutil.which("qmllint"), "/usr/lib/qt6/bin/qmllint")
QMLLINT = next((path for path in QMLLINT_CANDIDATES if path and Path(path).exists()), None)
GREETER = shutil.which("sddm-greeter-qt6")
# Os componentes não dependem do SDDM e passam pelo lint completo; o Main.qml usa os objetos
# de contexto do SDDM (sddm, userModel...), que o qmllint não conhece.
COMPONENTS = (
    "Avatar.qml",
    "Background.qml",
    "Clock.qml",
    "GlassPanel.qml",
    "Glyph.qml",
    "IconButton.qml",
    "LoginCard.qml",
    "PasswordField.qml",
    "SessionMenu.qml",
    "Style.qml",
)


def theme_files(token_data: dict[str, Any], mode: str = "glass") -> dict[str, bytes]:
    files = build.plan(parse_tokens(token_data), SRC_DIR, raster=fake_raster).files
    prefix = f"{mode}/{THEME}/"
    return {path.removeprefix(prefix): data for path, data in files.items() if path.startswith(prefix)}


def test_theme_has_what_sddm_needs(token_data: dict[str, Any]) -> None:
    files = theme_files(token_data)
    assert {"Main.qml", "metadata.desktop", "theme.conf", "fonts/InterVariable.ttf"} <= set(files)
    assert set(COMPONENTS) <= set(files)
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read_string(files["metadata.desktop"].decode("utf-8"))
    meta = parser["SddmGreeterTheme"]
    assert meta["MainScript"] == "Main.qml" and meta["ConfigFile"] == "theme.conf"
    assert meta["Theme-API"] == "2.0" and meta["QtVersion"] == "6", "o sddm-greeter-qt6 só carrega temas QtVersion=6"
    assert meta["Theme-Id"] == "GraphiteBlue"


def test_theme_carries_the_wallpaper_and_the_font(token_data: dict[str, Any]) -> None:
    """O usuário do SDDM não lê a pasta pessoal: o papel de parede e a Inter vão dentro do tema."""
    plan = build.plan(parse_tokens(token_data), SRC_DIR, raster=fake_raster).files
    files = theme_files(token_data)
    # Em PNG pronto, nos tamanhos do pacote de papel de parede: abrir leva ms, desenhar o SVG, segundos.
    for size in ("2560x1080", "5120x2160"):
        assert files[f"background-{size}.png"] == plan[f"glass/wallpapers/GraphiteBlue/contents/images/{size}.png"]
    assert not [name for name in files if name.endswith(".svg")], "nada de SVG para desenhar no login"
    vendored = (REPO_ROOT / "vendor/fonts/InterVariable.ttf").read_bytes()
    assert hashlib.sha256(files["fonts/InterVariable.ttf"]).digest() == hashlib.sha256(vendored).digest()
    assert "fonts/Inter-OFL.txt" in files, "a licença acompanha a fonte"


def test_theme_is_not_installed_in_the_home_folder() -> None:
    assert component_of(f"{THEME}/Main.qml") is None, "vai para /usr/share/sddm/themes pelo script de sistema"


def test_style_comes_from_the_tokens_and_the_mode(token_data: dict[str, Any]) -> None:
    glass = theme_files(token_data, "glass")["Style.qml"].decode("utf-8")
    solid = theme_files(token_data, "solid")["Style.qml"].decode("utf-8")
    assert "readonly property bool blur: true" in glass and "readonly property bool blur: false" in solid
    resolved = {color.hex.upper() for color in parse_tokens(token_data).colors.values()}
    colors = {c.upper() for c in re.findall(r'"(#[0-9A-Fa-f]{6})"', glass)}
    assert colors and colors <= resolved, colors - resolved
    files = theme_files(token_data)
    qml = b"".join(data for name, data in files.items() if name.endswith(".qml") and name != "Style.qml")
    assert not re.search(rb'"#[0-9A-Fa-f]{6}"', qml), "cores só em Style.qml, vindas dos tokens"


@pytest.fixture
def theme_dir(token_data: dict[str, Any], tmp_path: Path) -> Path:
    target = tmp_path / "GraphiteBlue"
    for relative, data in theme_files(token_data).items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return target


@pytest.mark.skipif(QMLLINT is None, reason="qmllint (Qt 6) não encontrado")
def test_qmllint_has_no_warnings(theme_dir: Path) -> None:
    assert QMLLINT is not None
    run = [QMLLINT, "--max-warnings", "0"]
    done = subprocess.run([*run, *COMPONENTS], cwd=theme_dir, capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    main = subprocess.run(
        [*run, "--unqualified", "disable", "Main.qml"],
        cwd=theme_dir,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert main.returncode == 0, main.stdout + main.stderr


# SDDM simulado: os objetos de contexto que o greeter expõe ao Main.qml, com os mesmos nomes.
# O cenário (one, two, none) define a lista de usuários. Os passos rodam em sequência e o
# resultado sai numa linha RESULT.
HARNESS = r"""
import QtQuick
import QtQuick.Window

Window {
    id: win
    width: 1920; height: 1080; visible: true
    property bool primaryScreen: scenario !== "secondary"
    property string scenario: "__SCENARIO__"
    property var result: ({})

    QtObject {
        id: sddm
        // Modo de teste do greeter: o serviço do SDDM não manda nome nem permissões.
        property string hostName: win.scenario === "testmode" ? "" : "estacao"
        property bool canPowerOff: win.scenario !== "testmode"
        property bool canReboot: win.scenario !== "testmode"
        property bool canSuspend: win.scenario !== "testmode"
        property bool canHibernate: win.scenario !== "testmode"
        property var calls: []
        signal loginFailed()
        signal loginSucceeded()
        signal informationMessage(string message)
        function login(user, password, session) { calls.push(["login", user, password, session]) }
        function powerOff() { calls.push(["powerOff"]) }
        function reboot() { calls.push(["reboot"]) }
        function suspend() { calls.push(["suspend"]) }
        function hibernate() { calls.push(["hibernate"]) }
    }
    ListModel {
        id: userModel
        property int lastIndex: 0
        property string lastUser: win.scenario === "hidden" ? "ana" : ""
        property bool containsAllUsers: win.scenario !== "hidden"
        property int disableAvatarsThreshold: 7
    }
    ListModel {
        id: sessionModel
        property int lastIndex: 0
        ListElement { name: "Plasma (Wayland)" }
        ListElement { name: "Plasma (X11)" }
    }
    QtObject {
        id: keyboard
        property bool capsLock: false
        property var layouts: win.scenario === "edge" ? [{ shortName: "br" }, { shortName: "us" }] : []
        property int currentLayout: 0
    }
    property bool readyAtLoad: false
    property var pending: null
    Timer { id: later; onTriggered: win.pending() }
    function after(ms, fn) { pending = fn; later.interval = ms; later.start() }
    QtObject { id: config }

    Component.onCompleted: {
        if (scenario === "nosessions")
            sessionModel.clear()
        const face = scenario === "edge" ? "__FACE__" : ""
        if (scenario !== "none")
            userModel.append({ name: "ana", realName: "Ana Souza", icon: face, needsPassword: true,
                               homeDir: "/home/ana" })
        if (scenario === "two")
            userModel.append({ name: "bruno", realName: "", icon: "", needsPassword: true,
                               homeDir: "/home/bruno" })
        loader.source = "__THEME__/Main.qml"
    }

    // O fundo precisa estar pronto já ao carregar: nada de tela vazia esperando a imagem.
    Loader { id: loader; anchors.fill: parent; onLoaded: win.readyAtLoad = win.find(item, "background").ready }

    function find(item, name) {
        if (!item) return null
        if (item.objectName === name) return item
        for (let i = 0; i < item.children.length; ++i) {
            const found = find(item.children[i], name)
            if (found) return found
        }
        return null
    }

    Timer {
        interval: 300; running: loader.status === Loader.Ready
        onTriggered: {
            const main = loader.item
            const card = find(main, "card")
            const password = find(card, "password")
            const input = find(password, "input")
            const warning = find(card, "warningText")
            const r = {}
            r.focused = input.activeFocus
            r.askUserName = card.askUserName
            r.shownName = card.shownName
            if (win.scenario === "none") {
                const user = find(card, "user")
                find(user, "input").text = "carla"
                input.text = "segredo"
                password.submit()
                r.calls = sddm.calls
                console.log("RESULT " + JSON.stringify(r))
                Qt.quit()
                return
            }
            if (win.scenario === "testmode") {
                input.text = "errada"
                password.submit()
                r.testmode = { busy: card.busy, warning: warning.text, text: input.text, enabled: input.enabled,
                               calls: sddm.calls.length }
                sddm.loginFailed()
                r.failedStillWorks = warning.text
                console.log("RESULT " + JSON.stringify(r))
                Qt.quit()
                return
            }
            if (win.scenario === "pam") {
                // A sequência real do SDDM 0.21 numa senha errada: a mensagem crua do PAM e duas recusas.
                input.text = "errada"
                password.submit()
                sddm.informationMessage("Authentication failure")
                sddm.loginFailed()
                r.pamGeneric = warning.text
                input.text = "nova"
                sddm.loginFailed()
                r.afterDuplicate = { text: input.text, busy: card.busy }
                password.noteKey(0, "A", false)
                r.capsUpper = warning.text
                password.noteKey(0, "A", true)
                r.capsShift = warning.text
                password.noteKey(0, "a", false)
                password.noteKey(Qt.Key_CapsLock, "", false)
                r.capsToggled = warning.text
                console.log("RESULT " + JSON.stringify(r))
                Qt.quit()
                return
            }
            if (win.scenario === "late") {
                card.answerTimeout = 100
                input.text = "primeira"
                password.submit()
                win.after(300, () => {
                    r.timedOut = warning.text
                    input.text = "redigitando"
                    sddm.loginFailed()
                    r.late = { text: input.text, warning: warning.text }
                    console.log("RESULT " + JSON.stringify(r))
                    Qt.quit()
                })
                return
            }
            if (win.scenario === "secondary") {
                r.cardVisible = card.visible
                r.powerVisible = find(main, "powerOff").visible
                win.requestActivate()
                win.after(300, () => {
                    r.focusedWhenActive = input.activeFocus
                    console.log("RESULT " + JSON.stringify(r))
                    Qt.quit()
                })
                return
            }
            if (win.scenario === "nosessions") {
                input.text = "segredo"
                password.submit()
                r.calls = sddm.calls
                r.warning = warning.text
                console.log("RESULT " + JSON.stringify(r))
                Qt.quit()
                return
            }
            if (win.scenario === "hidden") {
                r.userText = find(find(card, "user"), "input").text
                r.otherUserVisible = find(main, "otherUser").visible
                console.log("RESULT " + JSON.stringify(r))
                Qt.quit()
                return
            }
            if (win.scenario === "edge") {
                r.readyAtLoad = win.readyAtLoad
                r.hasPhoto = find(card, "avatar").hasPhoto
                r.photoSource = String(find(find(card, "avatar"), "photo").source)
                r.initials = find(card, "avatar").initials("Ana Souza")
                input.text = "x"
                password.submit()
                card.request()
                sddm.informationMessage("Conta bloqueada por 10 minutos")
                sddm.loginFailed()
                r.pam = warning.text
                const layout = find(main, "layout")
                r.layoutTab = layout.visible && layout.activeFocusOnTab
                layout.next()
                r.layout = keyboard.currentLayout
                find(main, "hibernate").clicked()
                r.otherUserVisible = find(main, "otherUser").visible
                main.toggleManualUser()
                r.manualAsk = card.askUserName
                find(find(card, "user"), "input").text = "dani"
                card.answerTimeout = 150
                input.text = "segredo"
                password.submit()
                r.calls = sddm.calls
                win.after(400, () => {
                    r.timeout = { busy: card.busy, warning: warning.text, enabled: input.enabled }
                    console.log("RESULT " + JSON.stringify(r))
                    Qt.quit()
                })
                return
            }
            if (win.scenario === "two") {
                input.text = "de outra pessoa"
                main.pickUser(1)
                r.clearedOnPick = input.text === ""
                r.shownAfterPick = card.shownName
                input.text = "segredo"
                password.submit()
                r.calls = sddm.calls
                console.log("RESULT " + JSON.stringify(r))
                Qt.quit()
                return
            }
            password.submit()
            r.emptyStillSent = sddm.calls.length
            sddm.calls = []
            card.busy = false
            input.text = "segredo"
            password.submit()
            r.busy = card.busy
            r.inputEnabled = input.enabled
            sddm.loginFailed()
            r.failed = { busy: card.busy, warning: warning.text, text: input.text, focused: input.activeFocus }
            keyboard.capsLock = true
            input.text = "x"
            r.caps = warning.text
            keyboard.capsLock = false
            sddm.informationMessage("Conta expira em 3 dias")
            r.info = warning.text
            find(main, "sessionMenu").chosen(1)
            password.submit()
            find(main, "suspend").clicked()
            find(main, "reboot").clicked()
            find(main, "powerOff").clicked()
            r.calls = sddm.calls
            sddm.loginSucceeded()
            r.leaving = main.leaving
            console.log("RESULT " + JSON.stringify(r))
            Qt.quit()
        }
    }
}
"""


def generic_face(tmp_path: Path) -> Path:
    """Uma imagem válida no caminho da foto genérica do SDDM (FacesDir/.face.icon)."""
    face = tmp_path / "usr/share/sddm/faces/.face.icon"
    face.parent.mkdir(parents=True, exist_ok=True)
    face.write_bytes(solid_png(96, 96, (128, 128, 128)))
    return face


def run_harness(theme_dir: Path, tmp_path: Path, scenario: str) -> dict[str, Any]:
    assert QML is not None
    harness = tmp_path / f"harness-{scenario}.qml"
    harness.write_text(
        HARNESS.replace("__THEME__", theme_dir.as_uri())
        .replace("__SCENARIO__", scenario)
        .replace("__FACE__", str(generic_face(tmp_path))),
        encoding="utf-8",
    )
    env = {**os.environ, "QT_FORCE_STDERR_LOGGING": "1", "QT_QPA_PLATFORM": "offscreen", "LC_ALL": "C.UTF-8"}
    done = subprocess.run([QML, str(harness)], capture_output=True, text=True, timeout=60, env=env, check=False)
    output = done.stdout + done.stderr
    lines = [line for line in output.splitlines() if "RESULT " in line]
    assert done.returncode == 0 and lines, f"qml falhou ({done.returncode}):\n{output}"
    # Avisos de QML do tema (binding quebrado, tipo errado) também reprovam.
    assert theme_dir.as_uri() not in output, output
    result: dict[str, Any] = json.loads(lines[-1].split("RESULT ", 1)[1])
    return result


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_login_flow_with_one_user(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "one")
    assert r["focused"], "o campo de senha começa com o foco: é só digitar"
    assert r["shownName"] == "Ana Souza" and not r["askUserName"]
    assert r["emptyStillSent"] == 1, "senha vazia também vai ao SDDM (contas sem senha)"
    assert r["busy"] and not r["inputEnabled"], "o campo trava enquanto o SDDM confere"
    assert r["failed"] == {"busy": False, "warning": "Senha incorreta. Tente de novo.", "text": "", "focused": True}
    assert r["caps"] == "Caps Lock ativado", "digitar apaga o erro; o Caps Lock aparece"
    assert r["info"] == "Conta expira em 3 dias"
    assert r["calls"] == [
        ["login", "ana", "segredo", 0],
        ["login", "ana", "x", 1],
        ["suspend"],
        ["reboot"],
        ["powerOff"],
    ]
    assert r["leaving"]


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_choosing_another_user(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "two")
    assert r["shownName"] == "Ana Souza"
    assert r["shownAfterPick"] == "bruno", "sem nome completo, mostra o usuário"
    assert r["clearedOnPick"], "a senha digitada para outro usuário não fica no campo"
    assert r["calls"] == [["login", "bruno", "segredo", 0]]


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_without_a_user_list_it_asks_for_the_user_name(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "none")
    assert r["askUserName"]
    assert r["calls"] == [["login", "carla", "segredo", 0]]


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_test_mode_answers_at_once(theme_dir: Path, tmp_path: Path) -> None:
    """No --test-mode não há quem confira a senha: o aviso vem na hora, sem os 15 s de espera."""
    r = run_harness(theme_dir, tmp_path, "testmode")
    assert r["testmode"] == {
        "busy": False,
        "warning": "Modo de teste: sem o serviço do SDDM, a senha não é conferida.",
        "text": "",
        "enabled": True,
        "calls": 1,
    }, "o pedido vai mesmo assim; se um SDDM responder, vale a resposta"
    assert r["failedStillWorks"] == "Senha incorreta. Tente de novo."


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_hidden_users_ask_for_the_user_name(theme_dir: Path, tmp_path: Path) -> None:
    """Como no Breeze: se a lista não tem todos os usuários, o nome é digitado (ninguém fica de fora)."""
    r = run_harness(theme_dir, tmp_path, "hidden")
    assert r["askUserName"] and not r["otherUserVisible"]
    assert r["userText"] == "ana" and r["focused"], "o último usuário já vem no campo; o foco vai para a senha"


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_wrong_password_as_sddm_really_reports_it(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "pam")
    assert r["pamGeneric"] == "Senha incorreta. Tente de novo.", "a falha genérica do PAM vira a frase do tema"
    assert r["afterDuplicate"] == {"text": "nova", "busy": False}, "a segunda recusa não apaga o que se digita"
    # Em Wayland o SDDM não informa o Caps Lock: o tema o deduz das letras.
    assert r["capsUpper"] == "Caps Lock ativado"
    assert r["capsShift"] == "Senha incorreta. Tente de novo.", "maiúscula com Shift: Caps Lock desligado"
    assert r["capsToggled"] == "Caps Lock ativado", "minúscula sem Shift e depois a tecla Caps Lock: ligado"


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_late_answer_does_not_erase_the_new_attempt(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "late")
    assert r["timedOut"] == "O sistema de login não respondeu. Tente de novo."
    assert r["late"] == {"text": "redigitando", "warning": "Senha incorreta. Tente de novo."}


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_every_screen_can_log_in(theme_dir: Path, tmp_path: Path) -> None:
    """O SDDM 0.21 não atualiza primaryScreen: se a tela principal sumir, a outra precisa do cartão."""
    r = run_harness(theme_dir, tmp_path, "secondary")
    assert r["cardVisible"] and r["powerVisible"]
    assert r["focusedWhenActive"], "a tela que fica ativa dá o foco à senha"


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_without_sessions_it_says_so_instead_of_waiting(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "nosessions")
    assert r["calls"] == [], "o SDDM não responderia a um índice de sessão inválido"
    assert r["warning"] == "Nenhuma sessão de desktop instalada: não há o que abrir."


@pytest.mark.skipif(QML is None, reason="qml6 (Qt 6) não encontrado")
def test_edge_cases_of_a_serious_login_screen(theme_dir: Path, tmp_path: Path) -> None:
    r = run_harness(theme_dir, tmp_path, "edge")
    assert r["readyAtLoad"], "o papel de parede já está no primeiro quadro"
    assert not r["hasPhoto"] and r["photoSource"] == "", "a foto genérica do SDDM nem é aberta"
    assert r["initials"] == "AS", "no lugar dela, as iniciais"
    assert r["pam"] == "Conta bloqueada por 10 minutos", "o motivo do sistema vale mais que a frase padrão"
    assert r["layoutTab"] and r["layout"] == 1, "o layout do teclado também se troca pelo teclado"
    assert r["otherUserVisible"] and r["manualAsk"], "'Outro usuário' leva ao campo de nome"
    assert r["calls"] == [["login", "ana", "x", 0], ["hibernate"], ["login", "dani", "segredo", 0]], (
        "um Enter repetido enquanto espera não manda a senha duas vezes"
    )
    assert r["timeout"] == {
        "busy": False,
        "warning": "O sistema de login não respondeu. Tente de novo.",
        "enabled": True,
    }, "sem resposta do SDDM, o cartão destrava (antes ficava preso)"


@pytest.mark.skipif(GREETER is None, reason="sddm-greeter-qt6 (pacote sddm) não encontrado")
def test_the_real_greeter_loads_the_theme(theme_dir: Path, tmp_path: Path) -> None:
    """O greeter do SDDM 0.21 em modo de teste, sem tela: carrega o Main.qml e segue aberto, sem erros de QML."""
    assert GREETER is not None
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "QT_FORCE_STDERR_LOGGING": "1",
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "LC_ALL": "C.UTF-8",
    }
    with pytest.raises(subprocess.TimeoutExpired) as running:
        subprocess.run(
            [GREETER, "--test-mode", "--theme", str(theme_dir)],
            capture_output=True,
            text=True,
            timeout=8,
            env=env,
            check=False,
        )
    raw = (running.value.stdout or b"") + (running.value.stderr or b"")
    output = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    assert f"Loading {theme_dir.as_uri()}/Main.qml" in output, output
    problems = [line for line in output.splitlines() if ".qml:" in line or "qt.svg" in line]
    assert not problems, "\n".join(problems)
