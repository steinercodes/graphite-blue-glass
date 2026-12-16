pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Cartão "Sistema": CPU, memória e disco em anéis, com o valor no centro e o nome embaixo.
Card {
    id: view

    // Percentuais de 0 a 100; NaN enquanto o sensor não responde.
    property real cpu: NaN
    property real memory: NaN
    property real disk: NaN
    signal openMonitor()

    function percent(value) {
        return isNaN(value) ? "–" : Math.round(value) + "%";
    }

    CardHeader {
        glyph: "pulse"
        glyphColor: view.style.violet
        title: S.t("Sistema")
        detail: S.t("Monitor")
        detailClickable: true
        onDetailClicked: view.openMonitor()
        Layout.fillWidth: true
    }

    RowLayout {
        spacing: 0
        Layout.fillWidth: true

        Repeater {
            model: [
                { label: S.t("CPU"), value: view.cpu },
                { label: S.t("Memória"), value: view.memory },
                { label: S.t("Disco"), value: view.disk }
            ]
            delegate: ColumnLayout {
                id: gauge
                required property var modelData
                spacing: view.style.gap
                Layout.fillWidth: true

                Ring {
                    value: isNaN(gauge.modelData.value) ? 0 : gauge.modelData.value / 100
                    color: view.style.accent
                    track: view.style.borderStrong
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 58
                    Layout.preferredHeight: 58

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
