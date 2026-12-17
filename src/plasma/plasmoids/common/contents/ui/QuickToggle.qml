pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Botão das configurações rápidas, como os do GNOME: uma pílula na cor de destaque quando ligado,
// com glifo, título e estado. Com `hasMenu`, a ponta direita é outro botão (a seta), que abre a
// lista do botão (redes, aparelhos, perfis) embaixo dele.
Rectangle {
    id: toggle

    property string glyph: ""
    property string title: ""
    property string subtitle: ""
    property bool checked: false
    property bool hasMenu: false
    property bool menuOpen: false
    signal clicked()
    signal menuClicked()

    readonly property Style style: Style {}
    readonly property color ink: checked ? style.textOnAccent : style.text
    readonly property int arrowWidth: 40

    implicitWidth: 160
    implicitHeight: 48
    radius: height / 2
    color: checked ? style.accent : style.input
    border.color: activeFocus ? style.accent : checked ? "transparent" : style.borderSubtle
    border.width: activeFocus ? 2 : 1
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: toggle.title
    Accessible.description: toggle.subtitle
    Accessible.checkable: true
    Accessible.checked: toggle.checked
    Accessible.onPressAction: toggle.clicked()

    Keys.onReturnPressed: toggle.clicked()
    Keys.onEnterPressed: toggle.clicked()
    Keys.onSpacePressed: toggle.clicked()
    Keys.onRightPressed: {
        if (toggle.hasMenu) {
            toggle.menuClicked();
        }
    }

    // Destaque de cada parte ao passar o mouse: a pílula inteira, recortada na parte.
    Item {
        id: main
        width: toggle.hasMenu ? toggle.width - toggle.arrowWidth : toggle.width
        height: toggle.height
        clip: true

        Rectangle {
            width: toggle.width
            height: toggle.height
            radius: toggle.radius
            color: toggle.ink
            opacity: mainMouse.containsMouse ? 0.1 : 0
        }
    }
    Item {
        objectName: "menuButton"
        visible: toggle.hasMenu
        x: toggle.width - width
        width: toggle.arrowWidth
        height: toggle.height
        clip: true

        Rectangle {
            x: -(toggle.width - parent.width)
            width: toggle.width
            height: toggle.height
            radius: toggle.radius
            color: toggle.ink
            opacity: arrowMouse.containsMouse ? 0.14 : toggle.menuOpen ? 0.08 : 0
        }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: 1
            height: parent.height / 2
            color: toggle.ink
            opacity: 0.25
        }
        Glyph {
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: -2
            width: 14
            height: 14
            name: toggle.menuOpen ? "chev-down" : "chev-right"
            color: toggle.ink
        }
        MouseArea {
            id: arrowMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: toggle.menuClicked()
        }
    }

    RowLayout {
        x: 14
        width: main.width - x - toggle.style.gap
        anchors.verticalCenter: parent.verticalCenter
        spacing: toggle.style.gap

        Glyph {
            name: toggle.glyph
            color: toggle.ink
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
        }
        ColumnLayout {
            spacing: 0
            Layout.fillWidth: true

            Text {
                text: toggle.title
                color: toggle.ink
                font.family: toggle.style.uiFamily
                font.pointSize: toggle.style.uiSize
                font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            // Texto puro: o nome da rede ou do aparelho vem de fora.
            Text {
                text: toggle.subtitle
                textFormat: Text.PlainText
                visible: text.length > 0
                color: toggle.checked ? toggle.style.textOnAccent : toggle.style.textMuted
                opacity: toggle.checked ? 0.8 : 1
                font.family: toggle.style.uiFamily
                font.pointSize: toggle.style.smallSize
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
    }
    MouseArea {
        id: mainMouse
        width: main.width
        height: toggle.height
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: toggle.clicked()
    }
}
