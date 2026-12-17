pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// O menu de um app, com o visual dos popups do Matiz. Um submenu abre no lugar, com uma linha de
// volta em cima, como nos menus do macOS na barra. Recebe as linhas de `Tray.menuRows` e avisa por
// sinais; as do app são texto de fora e saem como texto puro.
ColumnLayout {
    id: view

    property var rows: []
    // Nome do submenu aberto; vazio na raiz.
    property string title: ""
    // Dentro de um submenu (há para onde voltar), mesmo que ele não tenha título.
    property bool nested: false
    property bool loading: false

    signal triggered(int id)
    signal submenuRequested(int id, string label)
    signal back()

    readonly property Style style: Style {}
    readonly property bool toggles: rows.some(function (row) {
        return row.toggle.length > 0;
    })
    readonly property int rowHeight: 28

    spacing: 0

    function choose(row) {
        if (!row || row.separator || !row.enabled) {
            return;
        }
        if (row.submenu) {
            view.submenuRequested(row.id, row.label);
        } else {
            view.triggered(row.id);
        }
    }

    Keys.onUpPressed: list.decrementCurrentIndex()
    Keys.onDownPressed: list.incrementCurrentIndex()
    Keys.onReturnPressed: view.choose(view.rows[list.currentIndex])
    Keys.onEnterPressed: view.choose(view.rows[list.currentIndex])
    Keys.onLeftPressed: {
        if (view.nested) {
            view.back();
        }
    }

    Rectangle {
        objectName: "back"
        visible: view.nested
        radius: view.style.radiusSmall
        color: backMouse.containsMouse ? view.style.active : "transparent"
        Layout.fillWidth: true
        Layout.preferredHeight: view.rowHeight

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: view.style.gapTight
            anchors.rightMargin: view.style.gap
            spacing: view.style.gapTight

            Glyph {
                name: "chev-left"
                color: view.style.textSecondary
                Layout.preferredWidth: 14
                Layout.preferredHeight: 14
            }
            Text {
                text: view.title
                textFormat: Text.PlainText
                color: view.style.text
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
                font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
        MouseArea {
            id: backMouse
            anchors.fill: parent
            hoverEnabled: true
            onClicked: view.back()
        }
    }
    Rectangle {
        visible: view.nested
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        Layout.topMargin: 3
        Layout.bottomMargin: 3
    }

    Text {
        visible: view.rows.length === 0
        text: view.loading ? S.t("Carregando…") : S.t("Menu vazio")
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.uiSize
        Layout.margins: view.style.gap
    }

    ListView {
        id: list
        objectName: "rows"
        model: view.rows
        clip: true
        currentIndex: -1
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height
        visible: view.rows.length > 0
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, 16 * view.rowHeight)

        delegate: Item {
            id: line

            required property var modelData
            required property int index
            readonly property bool usable: modelData.enabled && !modelData.separator

            objectName: "row" + index
            width: ListView.view.width
            height: modelData.separator ? 7 : view.rowHeight

            Rectangle {
                visible: line.modelData.separator
                anchors.centerIn: parent
                width: parent.width - 2 * view.style.gapTight
                height: 1
                color: view.style.borderSubtle
            }
            Rectangle {
                visible: !line.modelData.separator
                anchors.fill: parent
                radius: view.style.radiusSmall
                color: line.usable && (rowMouse.containsMouse || list.currentIndex === line.index)
                    ? view.style.active : "transparent"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: view.style.gap
                    anchors.rightMargin: view.style.gap
                    spacing: view.style.gapTight

                    Glyph {
                        visible: view.toggles
                        opacity: line.modelData.checked ? 1 : 0
                        name: "check"
                        lineWidth: 2
                        color: view.style.accent
                        Layout.preferredWidth: 14
                        Layout.preferredHeight: 14
                    }
                    Text {
                        objectName: "label"
                        text: line.modelData.label
                        textFormat: Text.PlainText
                        color: line.modelData.enabled ? view.style.text : view.style.textDisabled
                        font.family: view.style.uiFamily
                        font.pointSize: view.style.uiSize
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Glyph {
                        visible: line.modelData.submenu
                        name: "chev-right"
                        color: view.style.textMuted
                        Layout.preferredWidth: 14
                        Layout.preferredHeight: 14
                    }
                }
            }
            MouseArea {
                id: rowMouse
                anchors.fill: parent
                enabled: line.usable
                hoverEnabled: true
                onClicked: view.choose(line.modelData)
            }
        }
    }
}
