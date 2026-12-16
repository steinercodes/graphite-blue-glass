// Pílula com a sessão escolhida; abre para cima a lista de sessões (Plasma Wayland, X11...).
// Teclado: Enter ou espaço abre; setas escolhem; Enter confirma; Esc fecha.
pragma ComponentBehavior: Bound

import QtQuick
import "Strings.js" as S

FocusScope {
    id: root

    required property Style style
    required property string fontFamily
    property var model
    property int currentIndex: 0
    property string currentName
    property real unit: 1
    property bool open: false

    signal chosen(int index)

    function choose(index: int): void {
        root.chosen(index)
        root.open = false
    }

    implicitWidth: pill.width
    implicitHeight: Math.round(40 * unit)
    activeFocusOnTab: true
    // Perder o foco (Tab, clique fora) fecha a lista.
    onActiveFocusChanged: if (!activeFocus) open = false
    Accessible.role: Accessible.ComboBox
    Accessible.name: S.t("Sessão: %1").arg(currentName)

    Keys.onPressed: event => {
        if (!root.open && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space)) {
            list.currentIndex = root.currentIndex
            root.open = true
        } else if (root.open && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)) {
            root.choose(list.currentIndex)
        } else if (root.open && event.key === Qt.Key_Escape) {
            root.open = false
        } else if (root.open && event.key === Qt.Key_Up) {
            list.decrementCurrentIndex()
        } else if (root.open && event.key === Qt.Key_Down) {
            list.incrementCurrentIndex()
        } else {
            return
        }
        event.accepted = true
    }

    Rectangle {
        id: pill

        height: parent.height
        width: row.implicitWidth + Math.round(36 * root.unit)
        radius: height / 2
        color: area.containsMouse || root.activeFocus || root.open ? root.style.active : root.style.surface
        opacity: area.containsMouse || root.activeFocus || root.open ? 0.95 : 0.6
        border.width: root.activeFocus ? 2 : 1
        border.color: root.activeFocus ? root.style.focus : root.style.borderStrong
    }

    Row {
        id: row

        anchors.centerIn: pill
        spacing: Math.round(8 * root.unit)

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.currentName
            color: root.style.text
            font.family: root.fontFamily
            font.pixelSize: Math.round(14 * root.unit)
            textFormat: Text.PlainText
        }

        Glyph {
            anchors.verticalCenter: parent.verticalCenter
            width: Math.round(16 * root.unit)
            height: width
            name: "chevron"
            color: root.style.textSecondary
            rotation: root.open ? 180 : 0

            Behavior on rotation {
                NumberAnimation { duration: 180 }
            }
        }
    }

    MouseArea {
        id: area

        anchors.fill: pill
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            list.currentIndex = root.currentIndex
            root.open = !root.open
            root.forceActiveFocus()
        }
    }

    Rectangle {
        id: menu

        anchors { left: pill.left; bottom: pill.top; bottomMargin: Math.round(10 * root.unit) }
        width: Math.max(pill.width, Math.round(260 * root.unit))
        height: list.contentHeight + Math.round(12 * root.unit)
        radius: root.style.radiusLarge
        color: root.style.surface
        border.width: 1
        border.color: root.style.borderStrong
        visible: opacity > 0
        opacity: root.open ? 1 : 0
        transform: Translate { y: root.open ? 0 : Math.round(6 * root.unit) }

        Behavior on opacity {
            NumberAnimation { duration: 160 }
        }

        ListView {
            id: list

            objectName: "sessions"
            anchors { fill: parent; margins: Math.round(6 * root.unit) }
            interactive: false
            model: root.model
            highlightFollowsCurrentItem: true
            highlightMoveDuration: 0
            highlight: Rectangle {
                radius: root.style.radiusMedium
                color: root.style.active
            }

            delegate: Item {
                id: entry

                required property int index
                required property string name

                width: ListView.view.width
                height: Math.round(36 * root.unit)

                Text {
                    anchors { left: parent.left; leftMargin: Math.round(12 * root.unit); verticalCenter: parent.verticalCenter }
                    text: entry.name
                    color: root.style.text
                    font.family: root.fontFamily
                    font.pixelSize: Math.round(14 * root.unit)
                    textFormat: Text.PlainText
                }

                Glyph {
                    anchors { right: parent.right; rightMargin: Math.round(12 * root.unit); verticalCenter: parent.verticalCenter }
                    width: Math.round(16 * root.unit)
                    height: width
                    name: "check"
                    color: root.style.accent
                    visible: entry.index === root.currentIndex
                }

                MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: list.currentIndex = entry.index
                    onClicked: root.choose(entry.index)
                }
            }
        }
    }
}
