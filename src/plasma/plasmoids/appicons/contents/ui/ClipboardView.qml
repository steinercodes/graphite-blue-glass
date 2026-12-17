pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kitemmodels as KItemModels
import "Strings.js" as S

// Histórico da área de transferência, no item da bandeja: busca, o mais recente em cima, e um
// clique devolve o item para a área de transferência. Recebe o modelo do Klipper do Plasma
// (`org.kde.plasma.private.clipboard`, papéis `display`, `decoration`, `uuid`, `type` (2 texto,
// 4 imagem, 8 endereços) e `starred`, verificado no Plasma 6.8.4) e avisa por sinais.
ColumnLayout {
    id: view

    property var history: null

    signal chosen(string uuid)
    signal removed(string uuid)
    signal clearRequested()
    signal configureRequested()

    readonly property Style style: Style {}
    readonly property int count: filtered.count

    function focusSearch() {
        search.text = "";
        search.forceActiveFocus();
    }

    spacing: style.gap

    CardHeader {
        glyph: "clipboard"
        title: S.t("Área de transferência")
        detail: view.history && view.history.count > 0 ? S.t("Limpar") : ""
        detailClickable: true
        onDetailClicked: view.clearRequested()
        Layout.fillWidth: true
    }

    Rectangle {
        radius: view.style.radiusSmall
        color: view.style.input
        border.color: search.activeFocus ? view.style.accent : view.style.borderSubtle
        implicitHeight: 30
        Layout.fillWidth: true

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: view.style.gap
            anchors.rightMargin: view.style.gap
            spacing: view.style.gap

            Glyph {
                name: "search"
                color: view.style.textMuted
                Layout.preferredWidth: 14
                Layout.preferredHeight: 14
            }
            TextInput {
                id: search
                objectName: "search"
                color: view.style.text
                selectionColor: view.style.accent
                selectedTextColor: view.style.textOnAccent
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
                clip: true
                Layout.fillWidth: true
                Keys.onDownPressed: list.forceActiveFocus()
                Keys.onReturnPressed: {
                    if (list.count > 0) {
                        list.itemAtIndex(0).choose(); // qmllint disable missing-property
                    }
                }

                Text {
                    visible: search.text.length === 0
                    text: S.t("Buscar…")
                    color: view.style.textMuted
                    font: search.font
                }
            }
        }
    }

    KItemModels.KSortFilterProxyModel {
        id: filtered
        sourceModel: view.history
        filterRoleName: "display"
        filterString: search.text
        filterCaseSensitivity: Qt.CaseInsensitive
    }

    ListView {
        id: list
        objectName: "entries"
        model: filtered
        clip: true
        spacing: view.style.gapTight
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: true
        visible: view.count > 0
        Layout.fillWidth: true
        Layout.fillHeight: true

        delegate: Rectangle {
            id: entry

            required property int index
            required property var model
            readonly property bool image: model.type === 4
            readonly property bool hot: mouse.containsMouse || entry.ListView.isCurrentItem && list.activeFocus

            function choose() {
                view.chosen(String(entry.model.uuid));
            }

            objectName: "entry" + index
            width: ListView.view.width
            implicitHeight: Math.max(content.implicitHeight, 24) + 2 * view.style.gap
            radius: view.style.radiusMedium
            color: entry.hot ? view.style.active : view.style.card
            border.color: view.style.borderSubtle

            Keys.onReturnPressed: entry.choose()
            Keys.onDeletePressed: view.removed(String(entry.model.uuid))

            RowLayout {
                id: content
                anchors.fill: parent
                anchors.margins: view.style.gap
                spacing: view.style.gap

                Image {
                    visible: entry.image
                    source: entry.image ? entry.model.decoration : ""
                    sourceSize.height: 56
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    Layout.preferredHeight: entry.image ? 56 : 0
                    Layout.maximumWidth: 200
                }
                // Texto puro: o que foi copiado é de fora e o Text interpretaria HTML.
                Text {
                    objectName: "text"
                    visible: !entry.image
                    // Só junta os espaços: um "<div>" copiado é o que foi copiado, e aparece.
                    text: String(entry.model.display ?? "").slice(0, 400).replace(/\s+/g, " ").trim()
                    textFormat: Text.PlainText
                    color: view.style.text
                    font.family: entry.model.type === 8 ? view.style.monoFamily : view.style.uiFamily
                    font.pointSize: view.style.uiSize
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Item {
                    visible: entry.image
                    Layout.fillWidth: true
                }
                Item {
                    objectName: "star"
                    opacity: entry.hot || entry.model.starred === true ? 1 : 0
                    Layout.preferredWidth: 20
                    Layout.preferredHeight: 20
                    Layout.alignment: Qt.AlignTop

                    Glyph {
                        anchors.centerIn: parent
                        width: 14
                        height: 14
                        name: "star"
                        color: entry.model.starred === true ? view.style.accent
                             : starMouse.containsMouse ? view.style.text : view.style.textSecondary
                    }
                    MouseArea {
                        id: starMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: entry.model.starred = !(entry.model.starred === true)
                    }
                }
                Item {
                    objectName: "remove"
                    opacity: entry.hot ? 1 : 0
                    Layout.preferredWidth: 20
                    Layout.preferredHeight: 20
                    Layout.alignment: Qt.AlignTop

                    Glyph {
                        anchors.centerIn: parent
                        width: 12
                        height: 12
                        name: "close"
                        color: removeMouse.containsMouse ? view.style.text : view.style.textSecondary
                    }
                    MouseArea {
                        id: removeMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: view.removed(String(entry.model.uuid))
                    }
                }
            }
            // Embaixo dos botões, que ficam por cima e levam o clique deles.
            MouseArea {
                id: mouse
                anchors.fill: parent
                z: -1
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: entry.choose()
            }
        }
    }

    ColumnLayout {
        visible: view.count === 0
        spacing: view.style.gap
        Layout.fillWidth: true
        Layout.fillHeight: true

        Item { Layout.fillHeight: true }
        Glyph {
            name: "clipboard"
            color: view.style.textMuted
            Layout.preferredWidth: 32
            Layout.preferredHeight: 32
            Layout.alignment: Qt.AlignHCenter
        }
        Text {
            objectName: "empty"
            text: search.text.length > 0 ? S.t("Nada encontrado") : S.t("A área de transferência está vazia")
            color: view.style.textMuted
            font.family: view.style.uiFamily
            font.pointSize: view.style.uiSize
            Layout.alignment: Qt.AlignHCenter
        }
        Item { Layout.fillHeight: true }
    }

    Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
    }
    MenuRow {
        glyph: "gear"
        label: S.t("Configurar a área de transferência…")
        onActivated: view.configureRequested()
        Layout.fillWidth: true
    }
}
