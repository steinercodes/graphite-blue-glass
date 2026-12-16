// Barra lateral: locais do KDE (os mesmos do Dolphin) com contagem, por seção;
// lixeira e armazenamento no rodapé.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    required property var ui
    required property var folder
    required property var places
    required property var operations

    color: ui.surface("color.surface.complementary", "sidebar")

    function sameUrl(a, b) {
        return String(a).replace(/\/$/, "") === String(b).replace(/\/$/, "");
    }

    component PlaceRow: Rectangle {
        id: row
        property string label: ""
        property string glyph: ""
        property string tint: ""
        property string count: ""
        property bool current: false
        property bool ejectable: false
        // Pasta onde soltar itens arrastados (vazio: não aceita).
        property string dropUrl: ""
        property bool dropHover: false
        signal clicked
        signal middleClicked
        signal menuRequested
        signal ejectClicked

        implicitHeight: root.ui.geometry.control_height + 4
        radius: root.ui.geometry.radius_medium
        color: dropHover ? root.ui.alpha("color.selection.background", 0.3)
             : current ? root.ui.color("color.surface.active")
             : area.containsMouse ? root.ui.alpha("color.surface.active", 0.5) : "transparent"
        border.width: dropHover ? root.ui.geometry.border_width : 0
        border.color: root.ui.color("color.selection.background")

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            spacing: 10
            Glyph {
                path: root.ui.glyph(row.glyph)
                color: root.ui.color(row.tint)
                size: 16
            }
            Text {
                Layout.fillWidth: true
                text: row.label
                elide: Text.ElideRight
                color: row.current ? root.ui.color("color.text.primary") : root.ui.color("color.text.secondary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
            }
            Text {
                visible: !row.ejectable
                text: row.count
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt
            }
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
            onClicked: mouse => {
                if (mouse.button === Qt.RightButton)
                    row.menuRequested();
                else if (mouse.button === Qt.MiddleButton)
                    row.middleClicked();
                else
                    row.clicked();
            }
        }
        DropArea {
            anchors.fill: parent
            enabled: row.dropUrl !== ""
            onEntered: row.dropHover = true
            onExited: row.dropHover = false
            onDropped: drop => {
                row.dropHover = false;
                if (drop.hasUrls) {
                    root.operations.drop(drop.urls, row.dropUrl);
                    drop.accept(Qt.CopyAction);
                }
            }
        }
        IconButton {
            visible: row.ejectable
            anchors.right: parent.right
            anchors.rightMargin: 4
            anchors.verticalCenter: parent.verticalCenter
            implicitWidth: 24
            implicitHeight: 24
            ui: root.ui
            glyph: "up"
            tip: i18n.t("Ejetar / desmontar")
            onClicked: row.ejectClicked()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 2

        // Soltar uma pasta no espaço livre da lista a acrescenta aos locais, como no Dolphin.
        DropArea {
            Layout.fillWidth: true
            Layout.fillHeight: true
            onDropped: drop => {
                for (const url of drop.urls)
                    root.places.addPlace(url);
                drop.accept(Qt.LinkAction);
            }

        ListView {
            id: list
            anchors.fill: parent
            clip: true
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            model: root.places
            section.property: "section"
            section.delegate: Text {
                required property string section
                width: list.width
                leftPadding: 10
                topPadding: section === i18n.t("Locais") ? 6 : 14
                bottomPadding: 6
                text: section
                color: root.ui.color("color.text.muted")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.small_size_pt
                font.weight: Font.DemiBold
            }
            // Os papéis vêm por `model`: redeclarar label, glyph etc. esconderia as
            // propriedades do PlaceRow que as ligações internas dele usam.
            delegate: PlaceRow {
                required property int index
                required property var model
                width: list.width
                label: model.label
                glyph: model.glyph
                tint: model.tint
                count: model.count
                ejectable: model.ejectable
                dropUrl: model.setupNeeded ? "" : String(model.url)
                current: root.sameUrl(model.url, root.folder.url)
                onClicked: root.places.activate(index)
                onMiddleClicked: root.folder.openInNewTab(model.url)
                onEjectClicked: root.places.eject(index)
                onMenuRequested: {
                    placeMenu.row = index;
                    placeMenu.url = model.url;
                    placeMenu.removable = !model.ejectable;
                    placeMenu.popup();
                }
            }
        }
        }

        PlaceRow {
            Layout.fillWidth: true
            label: i18n.t("Lixeira")
            glyph: root.places.trashCount > 0 ? "trash-full" : "trash"
            tint: "color.text.secondary"
            count: root.places.trashCount > 0 ? String(root.places.trashCount) : ""
            current: root.folder.isTrash
            dropUrl: "trash:/"
            onClicked: root.folder.url = "trash:/"
            onMiddleClicked: root.folder.openInNewTab("trash:/")
            onMenuRequested: trashMenu.popup()
        }

        // Armazenamento da partição da pasta atual (ou da pessoal, fora de pastas locais).
        Rectangle {
            Layout.fillWidth: true
            Layout.topMargin: 8
            visible: root.operations.freeSpace !== ""
            implicitHeight: storageColumn.implicitHeight + 2 * 12
            radius: root.ui.geometry.radius_medium
            color: root.ui.alpha("color.surface.card", 0.6)
            border.width: root.ui.geometry.border_width
            border.color: root.ui.color("color.border.subtle")

            ColumnLayout {
                id: storageColumn
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: i18n.t("Armazenamento")
                        color: root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt
                    }
                    Text {
                        text: root.operations.freeSpace
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.small_size_pt
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 4
                    radius: 2
                    color: root.ui.color("color.surface.active")
                    Rectangle {
                        width: parent.width * Math.min(1, Math.max(0, root.operations.usedFraction))
                        height: parent.height
                        radius: parent.radius
                        // Quase cheio: o aviso do tema.
                        color: root.operations.usedFraction > 0.9 ? root.ui.color("color.state.negative") : root.ui.color("color.accent.base")
                    }
                }
            }
        }
    }

    ThemedMenu {
        id: placeMenu
        property int row: -1
        property url url
        property bool removable: true
        ui: root.ui
        Action { text: i18n.t("Abrir"); onTriggered: root.places.activate(placeMenu.row) }
        Action { text: i18n.t("Abrir em nova aba"); onTriggered: root.folder.openInNewTab(placeMenu.url) }
        Action { text: i18n.t("Abrir terminal aqui"); onTriggered: root.operations.openTerminal(placeMenu.url) }
        Action { text: i18n.t("Propriedades"); onTriggered: root.operations.properties([placeMenu.url]) }
        Action { text: i18n.t("Remover dos locais"); enabled: placeMenu.removable; onTriggered: root.places.removePlace(placeMenu.row) }
    }

    ThemedMenu {
        id: trashMenu
        ui: root.ui
        Action { text: i18n.t("Abrir"); onTriggered: root.folder.url = "trash:/" }
        Action { text: i18n.t("Esvaziar a lixeira"); enabled: root.places.trashCount > 0; onTriggered: root.operations.emptyTrashRequested() }
    }
}
