// Matiz: tela de login do SDDM (Theme-API 2.0, Qt 6).
// O SDDM cria um Main.qml por tela e expõe, no contexto: sddm (login e energia),
// userModel, sessionModel, keyboard, config e primaryScreen. Só este arquivo os usa;
// os componentes recebem tudo por propriedades e podem ser testados sem o SDDM.
pragma ComponentBehavior: Bound

import QtQuick
import "Strings.js" as S

Item {
    id: root

    width: 1920
    height: 1080

    readonly property real unit: Math.max(0.65, height / 1080)
    readonly property string fontFamily: inter.status === FontLoader.Ready ? inter.font.family : theme.uiFamily
    // Todas as telas mostram o login, como o Breeze: o SDDM 0.21 grava primaryScreen uma vez só,
    // e, se a tela principal for desligada, a que sobra ficaria sem cartão (sem onde digitar).
    // A senha ganha o foco na tela principal ao abrir e em qualquer tela quando ela fica ativa.
    readonly property bool primary: primaryScreen
    readonly property bool windowActive: Window.active
    onWindowActiveChanged: if (windowActive) card.focusInput()
    property bool leaving: false
    // "Outro usuário": digitar o nome em vez de escolher na lista.
    property bool manualUser: false
    // O serviço do SDDM manda o nome do computador e as permissões de energia assim que o greeter
    // conecta. Sem nada disso, é o modo de teste (`--test-mode`), sem ninguém para conferir a senha.
    readonly property bool connected: (sddm.hostName ?? "") !== "" || (sddm.canPowerOff ?? false)
        || (sddm.canReboot ?? false) || (sddm.canSuspend ?? false)
    // Como no Breeze: sem a lista completa (usuários ocultos) ou com usuários demais, o nome é digitado.
    readonly property bool listUsers: users.count > 0 && (userModel.containsAllUsers ?? true)
        && users.count <= (userModel.disableAvatarsThreshold ?? 7)

    property int userIndex: userModel.lastIndex >= 0 ? userModel.lastIndex : 0
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    readonly property UserRecord user: users.count > 0 ? users.objectAt(Math.min(userIndex, users.count - 1)) as UserRecord : null
    readonly property SessionRecord session: sessions.count > 0
        ? sessions.objectAt(Math.min(sessionIndex, sessions.count - 1)) as SessionRecord : null

    // Uma linha de userModel e de sessionModel, com os papéis que o tema usa.
    component UserRecord: QtObject {
        required property string name
        required property string realName
        required property string icon
        required property bool needsPassword
    }

    component SessionRecord: QtObject {
        required property string name
    }
    readonly property var layouts: keyboard.layouts ?? []

    Style {
        id: theme
    }

    FontLoader {
        id: inter

        source: "fonts/InterVariable.ttf"
    }

    Instantiator {
        id: users

        model: userModel
        delegate: UserRecord {}
    }

    Instantiator {
        id: sessions

        model: sessionModel
        delegate: SessionRecord {}
    }

    Background {
        id: background

        objectName: "background"
        anchors.fill: parent
        style: theme
    }

    Item {
        id: stage

        anchors.fill: parent
        opacity: root.leaving ? 0 : 1

        Behavior on opacity {
            NumberAnimation { duration: 200; easing.type: Easing.InQuad }
        }

        // Clicar fora de tudo devolve o foco à senha (e fecha o menu de sessões).
        MouseArea {
            anchors.fill: parent
            onClicked: card.focusInput()
        }

        Clock {
            id: clock

            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.round(parent.height * 0.1)
            style: theme
            fontFamily: root.fontFamily
            unit: root.unit
        }

        LoginCard {
            id: card

            objectName: "card"
            width: implicitWidth
            height: implicitHeight
            x: Math.round((root.width - width) / 2)
            y: Math.round(root.height * 0.53 - height / 2)
            unit: root.unit
            style: theme
            fontFamily: root.fontFamily
            backdrop: background
            area: Qt.rect(x, y, width, height)
            focus: true
            askUserName: !root.listUsers || root.manualUser
            connected: root.connected
            presetUser: root.listUsers ? "" : (userModel.lastUser ?? "")
            blockReason: sessions.count === 0 ? S.t("Nenhuma sessão de desktop instalada: não há o que abrir.") : ""
            userName: root.user?.name ?? ""
            realName: root.user?.realName ?? ""
            icon: root.user?.icon ?? ""
            needsPassword: root.user?.needsPassword ?? true
            capsLock: keyboard.capsLock
            onLoginRequest: (name, password) => sddm.login(name, password, root.sessionIndex)
        }

        // Alterna entre a lista de usuários e digitar o nome (contas que a lista não mostra).
        Text {
            id: otherUser

            objectName: "otherUser"
            visible: root.listUsers
            anchors { horizontalCenter: parent.horizontalCenter; top: others.visible ? others.bottom : card.bottom }
            anchors.topMargin: Math.round(18 * root.unit)
            text: root.manualUser ? S.t("Voltar à lista de usuários") : S.t("Outro usuário")
            color: otherArea.containsMouse || activeFocus ? theme.text : theme.textSecondary
            font.family: root.fontFamily
            font.pixelSize: Math.round(14 * root.unit)
            font.underline: activeFocus
            textFormat: Text.PlainText
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: text
            Keys.onReturnPressed: root.toggleManualUser()
            Keys.onEnterPressed: root.toggleManualUser()
            Keys.onSpacePressed: root.toggleManualUser()

            MouseArea {
                id: otherArea

                anchors { fill: parent; margins: -Math.round(6 * root.unit) }
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.toggleManualUser()
            }
        }

        // Outros usuários: fotos pequenas embaixo do cartão, só quando há mais de um.
        Row {
            id: others

            anchors { horizontalCenter: parent.horizontalCenter; top: card.bottom; topMargin: Math.round(22 * root.unit) }
            spacing: Math.round(12 * root.unit)
            visible: root.listUsers && !root.manualUser && users.count > 1

            Repeater {
                model: users.count > 1 ? userModel : null

                Item {
                    id: other

                    required property int index
                    required property string name
                    required property string realName
                    required property string icon

                    width: Math.round(44 * root.unit)
                    height: width
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: realName !== "" ? realName : name
                    Keys.onReturnPressed: root.pickUser(index)
                    Keys.onSpacePressed: root.pickUser(index)
                    opacity: index === root.userIndex ? 1 : (pick.containsMouse || activeFocus ? 0.9 : 0.55)

                    Avatar {
                        anchors.fill: parent
                        style: theme
                        fontFamily: root.fontFamily
                        source: other.icon
                        label: other.realName !== "" ? other.realName : other.name
                        active: other.index === root.userIndex || other.activeFocus
                    }

                    MouseArea {
                        id: pick

                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.pickUser(other.index)
                    }
                }
            }
        }

        Row {
            id: leftBar

            anchors { left: parent.left; bottom: parent.bottom; margins: Math.round(36 * root.unit) }
            spacing: Math.round(10 * root.unit)

            SessionMenu {
                objectName: "sessionMenu"
                style: theme
                fontFamily: root.fontFamily
                unit: root.unit
                model: sessionModel
                currentIndex: root.sessionIndex
                currentName: root.session?.name ?? ""
                visible: sessions.count > 1
                onChosen: index => {
                    root.sessionIndex = index
                    card.focusInput()
                }
            }

            Rectangle {
                id: layoutPill

                objectName: "layout"
                readonly property bool lit: layoutArea.containsMouse || activeFocus

                function next(): void {
                    keyboard.currentLayout = (keyboard.currentLayout + 1) % root.layouts.length
                }

                visible: root.layouts.length > 1
                height: Math.round(40 * root.unit)
                width: layoutText.implicitWidth + Math.round(52 * root.unit)
                radius: height / 2
                color: lit ? theme.active : theme.surface
                opacity: lit ? 0.95 : 0.6
                border.width: activeFocus ? 2 : 1
                border.color: activeFocus ? theme.focus : theme.borderStrong
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: S.t("Teclado: %1").arg(layoutText.text)
                Keys.onReturnPressed: next()
                Keys.onEnterPressed: next()
                Keys.onSpacePressed: next()

                Glyph {
                    anchors { left: parent.left; leftMargin: Math.round(14 * root.unit); verticalCenter: parent.verticalCenter }
                    width: Math.round(18 * root.unit)
                    height: width
                    name: "keyboard"
                    color: theme.textSecondary
                }

                Text {
                    id: layoutText

                    anchors { right: parent.right; rightMargin: Math.round(16 * root.unit); verticalCenter: parent.verticalCenter }
                    text: (root.layouts[keyboard.currentLayout]?.shortName ?? "").toUpperCase()
                    color: theme.text
                    font.family: root.fontFamily
                    font.pixelSize: Math.round(14 * root.unit)
                    textFormat: Text.PlainText
                }

                MouseArea {
                    id: layoutArea

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: layoutPill.next()
                }
            }
        }

        Row {
            id: powerBar

            anchors { right: parent.right; bottom: parent.bottom; margins: Math.round(36 * root.unit) }
            spacing: Math.round(14 * root.unit)

            IconButton {
                objectName: "suspend"
                style: theme
                fontFamily: root.fontFamily
                unit: root.unit
                glyph: "suspend"
                label: S.t("Suspender")
                visible: sddm.canSuspend
                onClicked: sddm.suspend()
            }

            IconButton {
                objectName: "hibernate"
                style: theme
                fontFamily: root.fontFamily
                unit: root.unit
                glyph: "hibernate"
                label: S.t("Hibernar")
                visible: sddm.canHibernate ?? false
                onClicked: sddm.hibernate()
            }

            IconButton {
                objectName: "reboot"
                style: theme
                fontFamily: root.fontFamily
                unit: root.unit
                glyph: "restart"
                label: S.t("Reiniciar")
                visible: sddm.canReboot
                onClicked: sddm.reboot()
            }

            IconButton {
                objectName: "powerOff"
                style: theme
                fontFamily: root.fontFamily
                unit: root.unit
                glyph: "power"
                label: S.t("Desligar")
                visible: sddm.canPowerOff
                onClicked: sddm.powerOff()
            }
        }

        Text {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: Math.round(44 * root.unit) }
            text: sddm.hostName ?? ""
            color: theme.textMuted
            font.family: root.fontFamily
            font.pixelSize: Math.round(13 * root.unit)
            font.letterSpacing: Math.round(1 * root.unit)
            textFormat: Text.PlainText
        }
    }

    function pickUser(index: int): void {
        root.userIndex = index
        card.clear()
        card.focusInput()
    }

    function toggleManualUser(): void {
        root.manualUser = !root.manualUser
        card.clear()
        // Espera o campo de usuário aparecer (ou sumir) antes de mover o foco.
        Qt.callLater(card.focusInput)
    }

    Connections {
        target: sddm

        function onLoginFailed(): void {
            card.fail()
        }

        function onLoginSucceeded(): void {
            // O SDDM encerra o greeter logo depois; a transição pode não terminar.
            root.leaving = true
        }

        function onInformationMessage(message: string): void {
            card.inform(message)
        }
    }

    Component.onCompleted: {
        if (root.primary)
            card.focusInput()
    }
}
