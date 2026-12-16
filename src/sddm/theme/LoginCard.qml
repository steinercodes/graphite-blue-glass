// Cartão de login: foto, nome, senha e a linha de aviso (Caps Lock, senha errada ou
// mensagem do SDDM). Sem lista de usuários, pede também o nome de usuário.
// Não chama o SDDM: emite loginRequest; quem usa responde com fail() ou inform().
// Se não vier resposta em `answerTimeout` ms (o SDDM caiu, ou o greeter está em modo de
// teste, sem o serviço), o cartão destrava e avisa: a tela nunca fica presa esperando.
pragma ComponentBehavior: Bound

import QtQuick
import "Strings.js" as S

FocusScope {
    id: root

    required property Style style
    required property string fontFamily
    property real unit: 1
    property Item backdrop
    property rect area

    property string userName
    property string realName
    property string icon
    property bool needsPassword: true
    property bool askUserName: false
    property bool capsLock: false
    // Nome que o campo de usuário já traz (o último que entrou), quando não há lista.
    property string presetUser
    // Motivo para nem tentar (sem sessão instalada, por exemplo); vazio quando dá para entrar.
    property string blockReason

    property bool busy: false
    property string message
    property bool error: false
    // Mensagem do sistema (PAM) durante a tentativa atual, como "conta bloqueada".
    property string systemMessage
    // Há um pedido sem resposta. O SDDM avisa uma recusa duas vezes; só a primeira conta.
    property bool pending: false
    // O que o PAM diz numa senha errada qualquer: aí vale a frase do tema, mais clara.
    readonly property var genericFailures: ["Authentication failure", "Falha de autenticação"]
    property int answerTimeout: 15000
    // Falso no modo de teste do greeter (sem o serviço do SDDM): a senha não tem quem confira.
    property bool connected: true

    readonly property string shownName: realName !== "" ? realName : userName
    readonly property bool capsActive: capsLock || password.capsState === 1 || userField.capsState === 1
    readonly property string warning: error ? message : (capsActive ? S.t("Caps Lock ativado") : message)

    signal loginRequest(string user, string password)

    function request(): void {
        if (busy)
            return
        if (blockReason !== "") {
            error = true
            message = blockReason
            return
        }
        const user = askUserName ? userField.text.trim() : userName
        if (user === "") {
            userField.forceActiveFocus()
            return
        }
        error = false
        message = ""
        systemMessage = ""
        pending = true
        if (!connected) {
            // Avisa na hora em vez de esperar. O pedido vai mesmo assim: se houver um SDDM de
            // verdade respondendo, fail() e o login funcionam normalmente.
            loginRequest(user, password.text)
            password.text = ""
            message = S.t("Modo de teste: sem o serviço do SDDM, a senha não é conferida.")
            return
        }
        busy = true
        watchdog.restart()
        loginRequest(user, password.text)
    }

    // Senha recusada. Se o sistema explicou o motivo (conta bloqueada, senha expirada), ele vale
    // mais que a frase padrão.
    // Recusa repetida ou sem pedido é ignorada; a que chega depois do limite de espera mostra o
    // aviso sem apagar o que a pessoa já está digitando de novo.
    function fail(): void {
        if (!pending)
            return
        pending = false
        watchdog.stop()
        const waiting = busy
        busy = false
        error = true
        if (systemMessage !== "")
            message = systemMessage
        else
            message = askUserName ? S.t("Usuário ou senha incorretos.") : S.t("Senha incorreta. Tente de novo.")
        if (waiting) {
            password.text = ""
            shake.restart()
            focusInput()
        }
    }

    function inform(text: string): void {
        if (genericFailures.indexOf(text.trim()) >= 0)
            return
        message = text
        if (pending)
            systemMessage = text
    }

    // Troca de usuário: nada do que foi digitado para o anterior fica no campo.
    function clear(): void {
        watchdog.stop()
        pending = false
        busy = false
        error = false
        message = ""
        systemMessage = ""
        password.text = ""
    }

    function applyPreset(): void {
        if (askUserName && userField.text === "" && presetUser !== "")
            userField.text = presetUser
    }

    onPresetUserChanged: applyPreset()
    onAskUserNameChanged: applyPreset()

    function focusInput(): void {
        if (askUserName && userField.text === "")
            userField.forceActiveFocus()
        else
            password.forceActiveFocus()
    }

    Timer {
        id: watchdog

        interval: root.answerTimeout
        onTriggered: {
            root.busy = false
            root.error = true
            root.message = S.t("O sistema de login não respondeu. Tente de novo.")
            root.focusInput()
        }
    }

    implicitWidth: Math.round(400 * unit)
    // 36 px em cima; embaixo 16, porque a linha de aviso já reserva o próprio espaço.
    implicitHeight: content.implicitHeight + Math.round(52 * unit)

    GlassPanel {
        anchors.fill: parent
        style: root.style
        backdrop: root.backdrop
        area: root.area
        radius: Math.round(28 * root.unit)
    }

    Column {
        id: content

        objectName: "content"
        width: parent.width - Math.round(64 * root.unit)
        x: shake.rest
        y: Math.round(36 * root.unit)
        spacing: Math.round(14 * root.unit)

        Avatar {
            objectName: "avatar"
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.round(104 * root.unit)
            height: width
            style: root.style
            fontFamily: root.fontFamily
            source: root.icon
            label: root.shownName
            active: password.inputFocused || userField.inputFocused
            visible: !root.askUserName
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.askUserName ? S.t("Entrar") : root.shownName
            elide: Text.ElideRight
            color: root.style.text
            font.family: root.fontFamily
            font.pixelSize: Math.round(22 * root.unit)
            font.weight: Font.Medium
            textFormat: Text.PlainText
            bottomPadding: Math.round(6 * root.unit)
        }

        PasswordField {
            id: userField

            objectName: "user"
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            unit: root.unit
            style: root.style
            fontFamily: root.fontFamily
            placeholder: S.t("Usuário")
            secret: false
            showButton: false
            busy: root.busy
            visible: root.askUserName
            onAccepted: password.forceActiveFocus()
        }

        PasswordField {
            id: password

            objectName: "password"
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            unit: root.unit
            style: root.style
            fontFamily: root.fontFamily
            placeholder: root.needsPassword || root.askUserName ? S.t("Senha") : S.t("Sem senha: aperte Enter")
            busy: root.busy
            focus: true
            onAccepted: root.request()
            onTextChanged: if (text.length > 0) root.error = false
        }

        Item {
            width: parent.width
            height: Math.round(22 * root.unit)

            Row {
                objectName: "warning"
                anchors.centerIn: parent
                spacing: Math.round(6 * root.unit)
                opacity: root.warning !== "" ? 1 : 0

                Behavior on opacity {
                    NumberAnimation { duration: 200 }
                }

                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.round(16 * root.unit)
                    height: width
                    name: "capslock"
                    color: root.style.neutral
                    visible: root.capsActive && !root.error
                }

                Text {
                    objectName: "warningText"
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.warning
                    color: root.error ? root.style.negative : (root.capsActive ? root.style.neutral : root.style.textSecondary)
                    font.family: root.fontFamily
                    font.pixelSize: Math.round(14 * root.unit)
                    textFormat: Text.PlainText
                    Accessible.role: Accessible.AlertMessage
                    Accessible.name: text
                }
            }
        }
    }

    SequentialAnimation {
        id: shake

        // Medidos a partir da posição de repouso, não de content.x, que muda durante a animação.
        readonly property real rest: Math.round(32 * root.unit)
        readonly property real step: Math.round(10 * root.unit)

        NumberAnimation { target: content; property: "x"; to: shake.rest - shake.step; duration: 50; easing.type: Easing.OutQuad }
        NumberAnimation { target: content; property: "x"; to: shake.rest + shake.step; duration: 70; easing.type: Easing.InOutQuad }
        NumberAnimation { target: content; property: "x"; to: shake.rest - shake.step / 2; duration: 60; easing.type: Easing.InOutQuad }
        NumberAnimation { target: content; property: "x"; to: shake.rest; duration: 60; easing.type: Easing.OutQuad }
    }
}
