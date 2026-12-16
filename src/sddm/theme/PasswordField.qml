// Campo em pílula com o botão de entrar embutido. Enter ou o botão enviam; Esc limpa.
// Enquanto o SDDM confere a senha, o botão vira três pontos pulsando e o campo trava.
pragma ComponentBehavior: Bound

import QtQuick
import "Strings.js" as S

FocusScope {
    id: root

    required property Style style
    required property string fontFamily
    property string placeholder: S.t("Senha")
    property bool secret: true
    property bool busy: false
    property bool showButton: true
    property real unit: 1
    property alias text: input.text
    readonly property bool inputFocused: input.activeFocus
    // Caps Lock deduzido das letras digitadas: -1 sem pista, 0 desligado, 1 ligado. O SDDM 0.21
    // em Wayland não informa o estado do teclado (keyboard.capsLock fica sempre falso).
    property int capsState: -1

    signal accepted

    function noteKey(key: int, text: string, shift: bool): void {
        if (key === Qt.Key_CapsLock) {
            if (root.capsState >= 0)
                root.capsState = 1 - root.capsState
            return
        }
        if (text.length !== 1 || text.toUpperCase() === text.toLowerCase())
            return
        root.capsState = (text === text.toUpperCase()) !== shift ? 1 : 0
    }

    function submit(): void {
        if (!root.busy)
            root.accepted()
    }

    implicitWidth: Math.round(320 * unit)
    implicitHeight: Math.round(46 * unit)

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.style.input
        opacity: 0.92
        border.width: input.activeFocus ? 2 : 1
        border.color: input.activeFocus ? root.style.focus : root.style.borderStrong

        Behavior on border.color {
            ColorAnimation { duration: 180 }
        }
    }

    TextInput {
        id: input

        objectName: "input"
        anchors {
            left: parent.left
            right: button.visible ? button.left : parent.right
            verticalCenter: parent.verticalCenter
            leftMargin: Math.round(20 * root.unit)
            rightMargin: Math.round(10 * root.unit)
        }
        focus: true
        enabled: !root.busy
        clip: true
        color: root.style.text
        selectionColor: root.style.accent
        selectedTextColor: root.style.textOnAccent
        font.family: root.fontFamily
        font.pixelSize: Math.round(16 * root.unit)
        font.letterSpacing: root.secret && text.length > 0 ? Math.round(2 * root.unit) : 0
        echoMode: root.secret ? TextInput.Password : TextInput.Normal
        passwordCharacter: "●"
        passwordMaskDelay: 0
        Accessible.role: Accessible.EditableText
        Accessible.name: root.placeholder
        Accessible.passwordEdit: root.secret

        Keys.onPressed: event => root.noteKey(event.key, event.text, (event.modifiers & Qt.ShiftModifier) !== 0)
        Keys.onReturnPressed: root.submit()
        Keys.onEnterPressed: root.submit()
        Keys.onEscapePressed: text = ""

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.placeholder
            visible: input.text.length === 0
            color: root.style.textMuted
            font: input.font
            textFormat: Text.PlainText
        }
    }

    Rectangle {
        id: button

        objectName: "submit"
        visible: root.showButton
        anchors { right: parent.right; verticalCenter: parent.verticalCenter; rightMargin: Math.round(5 * root.unit) }
        width: parent.height - Math.round(10 * root.unit)
        height: width
        radius: width / 2
        color: area.containsMouse && !root.busy ? root.style.accentHover : root.style.accent
        opacity: input.text.length > 0 || root.busy ? 1 : 0.55

        Behavior on opacity {
            NumberAnimation { duration: 180 }
        }

        Glyph {
            anchors.centerIn: parent
            width: Math.round(18 * root.unit)
            height: width
            name: "arrow"
            color: root.style.textOnAccent
            strokeWidth: 2.2
            visible: !root.busy
        }

        Row {
            anchors.centerIn: parent
            spacing: Math.round(3 * root.unit)
            visible: root.busy

            Repeater {
                model: 3

                Rectangle {
                    id: dot

                    required property int index

                    width: Math.round(4 * root.unit)
                    height: width
                    radius: width / 2
                    color: root.style.textOnAccent

                    SequentialAnimation on opacity {
                        running: root.busy
                        loops: Animation.Infinite
                        PauseAnimation { duration: dot.index * 160 }
                        NumberAnimation { from: 0.3; to: 1; duration: 320 }
                        NumberAnimation { from: 1; to: 0.3; duration: 320 }
                        PauseAnimation { duration: (2 - dot.index) * 160 }
                    }
                }
            }
        }

        MouseArea {
            id: area

            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.submit()
        }

        Accessible.role: Accessible.Button
        Accessible.name: S.t("Entrar")
    }
}
