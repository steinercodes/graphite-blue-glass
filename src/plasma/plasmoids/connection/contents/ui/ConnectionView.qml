pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Connection.js" as Net
import "Strings.js" as S

// Popup da rede: estado, o interruptor do Wi-Fi (só com placa Wi-Fi) e as conexões, com a ativa
// marcada. Não conhece o NetworkManager: recebe um modelo com os papéis do Plasma (`Name`,
// `Section`, `ConnectionState`, `Type`) e avisa por sinais o que ligar e desligar.
ColumnLayout {
    id: view

    property string status: ""
    property string barGlyph: "ethernet"
    property bool wirelessAvailable: false
    property bool wirelessEnabled: false
    property var connections: null
    readonly property int rowHeight: 40
    readonly property int visibleRows: 6

    // A linha inteira do modelo (o delegate), para quem liga saber caminho e aparelho.
    signal toggled(var connection)
    signal wirelessToggled(bool enable)
    signal settingsRequested()

    readonly property Style style: Style {}

    spacing: style.gapTight

    CardHeader {
        glyph: view.barGlyph
        title: S.t("Rede")
        detail: view.status
        Layout.fillWidth: true
        Layout.bottomMargin: view.style.gapTight
    }

    // Wi-Fi: rótulo e interruptor.
    Rectangle {
        visible: view.wirelessAvailable
        radius: view.style.radiusSmall
        color: wifiMouse.containsMouse ? view.style.active : "transparent"
        Layout.fillWidth: true
        Layout.preferredHeight: 32

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: view.style.gap
            anchors.rightMargin: view.style.gap
            spacing: view.style.gap

            Glyph {
                name: view.wirelessEnabled ? "wifi" : "wifi-off"
                color: view.style.textSecondary
                Layout.preferredWidth: 16
                Layout.preferredHeight: 16
            }
            Text {
                text: S.t("Wi-Fi")
                color: view.style.text
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
                Layout.fillWidth: true
            }
            SwitchPill {
                objectName: "wifiSwitch"
                checked: view.wirelessEnabled
            }
        }
        MouseArea {
            id: wifiMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: view.wirelessToggled(!view.wirelessEnabled)
        }
    }

    Text {
        text: S.t("Conexões")
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
        font.weight: Font.DemiBold
        Layout.topMargin: view.style.gapTight
    }
    ListView {
        id: list
        model: view.connections
        clip: true
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        Layout.fillWidth: true
        Layout.preferredHeight: Math.max(1, Math.min(count, view.visibleRows)) * view.rowHeight

        delegate: ChoiceRow {
            id: item
            required property int index
            required property var model
            readonly property int connectionState: model.ConnectionState ?? 0
            objectName: "connection" + index
            width: ListView.view.width
            height: view.rowHeight
            glyph: Net.glyphForType(model.Type ?? 0)
            label: model.Name ?? ""
            detail: connectionState === Net.ACTIVATING ? S.t("Conectando…") : (model.Section ?? "")
            checked: connectionState === Net.ACTIVATED
            onActivated: view.toggled(item.model)
        }
    }
    Text {
        visible: list.count === 0
        text: S.t("Nenhuma conexão disponível")
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
        Layout.leftMargin: view.style.gap
    }

    Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        Layout.topMargin: view.style.gapTight
        Layout.bottomMargin: view.style.gapTight
    }
    MenuRow {
        glyph: "gear"
        label: S.t("Configurações de rede…")
        onActivated: view.settingsRequested()
        Layout.fillWidth: true
    }
}
