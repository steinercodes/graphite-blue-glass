// Barra de endereço: o caminho em partes clicáveis (do local conhecido mais próximo até a
// pasta atual). Clicar no espaço livre, Ctrl+L ou F6 trocam por um campo de texto que aceita
// caminhos, "~", caminhos relativos e URLs (sftp:, smb: ...).
import QtQuick
import QtQuick.Controls

Item {
    id: root
    required property var ui
    required property var folder
    property bool editing: false
    signal finished

    implicitHeight: ui.geometry.control_height

    function edit() {
        editing = true;
        field.text = folder.location;
        field.selectAll();
        field.forceActiveFocus();
    }
    function stop() {
        if (!editing)
            return;
        editing = false;
        finished();
    }

    // Clicar no espaço livre do caminho passa a editar.
    MouseArea {
        anchors.fill: parent
        visible: !root.editing
        onClicked: root.edit()
    }

    ListView {
        id: crumbs
        anchors.fill: parent
        visible: !root.editing
        orientation: ListView.Horizontal
        interactive: false
        clip: true
        spacing: 0
        model: root.folder.crumbs
        cacheBuffer: 4000 // poucas partes: todas existem, para medir
        // Caminho longo: mostra o fim (a pasta atual), começando numa parte inteira.
        function fit() {
            if (count === 0 || contentWidth <= width) {
                contentX = originX;
                return;
            }
            let start = count - 1;
            let used = itemAtIndex(start) ? itemAtIndex(start).width : 0;
            while (start > 0) {
                const previous = itemAtIndex(start - 1);
                if (!previous || used + previous.width > width)
                    break;
                used += previous.width;
                --start;
            }
            if (itemAtIndex(start))
                contentX = itemAtIndex(start).x;
        }
        onContentWidthChanged: Qt.callLater(fit)
        onWidthChanged: Qt.callLater(fit)

        delegate: Row {
            id: crumb
            required property var modelData
            required property int index
            readonly property bool last: index === crumbs.count - 1
            height: crumbs.height
            spacing: 2

            Glyph {
                visible: crumb.index > 0
                anchors.verticalCenter: parent.verticalCenter
                path: root.ui.glyph("chevron")
                color: root.ui.color("color.text.muted")
                size: 14
            }
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: content.implicitWidth + 12
                height: root.height - 4
                radius: root.ui.geometry.radius_small
                color: crumbArea.containsMouse ? root.ui.alpha("color.surface.active", 0.6) : "transparent"
                Row {
                    id: content
                    anchors.centerIn: parent
                    spacing: 6
                    Glyph {
                        visible: crumb.modelData.place
                        anchors.verticalCenter: parent.verticalCenter
                        path: root.ui.glyph(crumb.modelData.glyph)
                        color: root.ui.color("color.tint.cyan")
                        size: 15
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: crumb.modelData.label
                        color: crumb.last ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                        font.weight: crumb.last ? Font.DemiBold : Font.Normal
                    }
                }
                MouseArea {
                    id: crumbArea
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                    onClicked: mouse => {
                        if (mouse.button === Qt.MiddleButton)
                            root.folder.openInNewTab(crumb.modelData.url);
                        else if (!crumb.last)
                            root.folder.setUrl(crumb.modelData.url);
                        else
                            root.edit();
                    }
                }
            }
        }
    }

    TextField {
        id: field
        anchors.fill: parent
        visible: root.editing
        color: root.ui.color("color.text.primary")
        selectionColor: root.ui.color("color.selection.background")
        selectedTextColor: root.ui.color("color.text.on_selection")
        font.family: root.ui.typography.mono_family
        font.pointSize: root.ui.typography.mono_size_pt
        leftPadding: 10
        background: Rectangle {
            radius: root.ui.geometry.radius_medium
            color: root.ui.color("color.surface.input")
            border.width: root.ui.geometry.border_width
            border.color: root.ui.color("color.state.focus")
        }
        onAccepted: {
            const target = text;
            root.stop();
            root.folder.openLocation(target);
        }
        Keys.onEscapePressed: root.stop()
        onActiveFocusChanged: {
            if (!activeFocus)
                root.editing = false;
        }
    }
}
