pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Cartão "Sistema": CPU, memória e disco em anéis, com o valor no centro e o nome embaixo.
ColumnLayout {
    id: view

    // Percentuais de 0 a 100; NaN enquanto o sensor não responde.
    property real cpu: NaN
    property real memory: NaN
    property real disk: NaN
    signal openMonitor()

    readonly property Style style: Style {}

    function percent(value) {
        return isNaN(value) ? "–" : Math.round(value) + "%";
    }

    spacing: 14

    CardHeader {
        glyph: "pulse"
        glyphColor: view.style.violet
        title: "Sistema"
        detail: "Monitor"
        detailClickable: true
        onDetailClicked: view.openMonitor()
        Layout.fillWidth: true
    }

    RowLayout {
        spacing: 0
        Layout.fillWidth: true

        Repeater {
            model: [
                { label: "CPU", value: view.cpu },
                { label: "Memória", value: view.memory },
                { label: "Disco", value: view.disk }
            ]
            delegate: ColumnLayout {
                id: gauge
                required property var modelData
                spacing: 8
                Layout.fillWidth: true

                Ring {
                    value: isNaN(gauge.modelData.value) ? 0 : gauge.modelData.value / 100
                    color: view.style.accent
                    track: view.style.borderStrong
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 50
                    Layout.preferredHeight: 50

                    Text {
                        anchors.centerIn: parent
                        text: view.percent(gauge.modelData.value)
                        color: view.style.text
                        font.family: view.style.uiFamily
                        font.pointSize: view.style.smallSize
                        font.weight: Font.Medium
                    }
                }
                Text {
                    text: gauge.modelData.label
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                    horizontalAlignment: Text.AlignHCenter
                    // Um filho que estica deixa a coluna crescer; senão os três anéis se amontoam.
                    Layout.fillWidth: true
                }
            }
        }
    }
}
