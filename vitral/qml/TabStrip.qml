// Faixa de abas, mostrada quando há mais de uma. Clique troca de aba, botão do meio fecha,
// arrastar reordena; "+" abre uma aba na pasta atual.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property var ui
    required property var tabs
    implicitHeight: 38

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        spacing: 6

        ListView {
            id: strip
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.topMargin: 5
            Layout.bottomMargin: 5
            orientation: ListView.Horizontal
            spacing: 4
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: root.tabs
            currentIndex: root.tabs.current
            highlightFollowsCurrentItem: false
            onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
            // Abas dividem a largura, entre 120 e 240 px cada.
            readonly property real tabWidth: Math.max(120, Math.min(240, (width - (count - 1) * spacing) / Math.max(1, count)))

            delegate: Rectangle {
                id: tab
                required property int index
                required property string title
                required property bool split
                readonly property bool current: index === root.tabs.current
                width: strip.tabWidth
                height: strip.height
                radius: root.ui.geometry.radius_medium
                color: current ? root.ui.color("color.surface.active")
                     : tabArea.containsMouse ? root.ui.alpha("color.surface.active", 0.45) : "transparent"
                border.width: current ? root.ui.geometry.border_width : 0
                border.color: root.ui.color("color.border.strong")

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 4
                    spacing: 6
                    Glyph {
                        path: root.ui.glyph(tab.split ? "split" : "folder")
                        color: tab.current ? root.ui.color("color.tint.cyan") : root.ui.color("color.text.muted")
                        size: 14
                    }
                    Text {
                        Layout.fillWidth: true
                        text: tab.title
                        elide: Text.ElideMiddle
                        color: tab.current ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt + 1
                    }
                    IconButton {
                        ui: root.ui
                        glyph: "close"
                        tip: i18n.t("Fechar aba (Ctrl+W)")
                        implicitWidth: 22
                        implicitHeight: 22
                        opacity: tab.current || tabArea.containsMouse || hovered ? 1 : 0
                        onClicked: root.tabs.closeTab(tab.index)
                    }
                }
                MouseArea {
                    id: tabArea
                    anchors.fill: parent
                    anchors.rightMargin: 28 // o botão de fechar
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                    property real pressX: 0
                    onPressed: mouse => {
                        pressX = mouse.x;
                        if (mouse.button === Qt.LeftButton)
                            root.tabs.current = tab.index;
                    }
                    onClicked: mouse => {
                        if (mouse.button === Qt.MiddleButton)
                            root.tabs.closeTab(tab.index);
                    }
                    // Arrastar para os lados troca a aba de lugar com a vizinha.
                    onPositionChanged: mouse => {
                        if (!pressed || !(pressedButtons & Qt.LeftButton))
                            return;
                        const step = strip.tabWidth + strip.spacing;
                        const delta = mouse.x - pressX;
                        if (delta > step / 2 && tab.index < strip.count - 1)
                            root.tabs.moveTab(tab.index, tab.index + 1);
                        else if (delta < -step / 2 && tab.index > 0)
                            root.tabs.moveTab(tab.index, tab.index - 1);
                    }
                }
            }
        }

        IconButton {
            ui: root.ui
            glyph: "plus"
            tip: i18n.t("Nova aba (Ctrl+T)")
            onClicked: root.tabs.openTab(root.tabs.activeFolder.searchRoot, true)
        }
    }
}
