pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Calendar.js" as Calendar
import "Strings.js" as S

// Calendário do popup do relógio, desenhado pelo Matiz: o mês e o ano, "Hoje" e as setas em
// cima; embaixo, as semanas do mês, com hoje num quadrado da cor de destaque, o dia escolhido
// contornado e um ponto nos dias com lembrete. Setas, roda do mouse ou Page Up/Page Down trocam o
// mês; "Hoje" (ou Home) volta. A semana começa no dia do idioma do sistema.
ColumnLayout {
    id: view

    property date today: new Date()
    // Dia escolhido (o da agenda); clicar num dia o troca.
    property date selected: today
    // Dias com lembrete: { "aaaa-mm-dd": true }.
    property var marks: ({})
    property var locale: Qt.locale()
    property int firstDay: locale.firstDayOfWeek
    // Mês à vista; `reset()` o traz de volta para o de hoje.
    property int year: today.getFullYear()
    property int month: today.getMonth()
    signal picked(date day)

    readonly property Style style: Style {}
    readonly property bool atToday: year === today.getFullYear() && month === today.getMonth()
    readonly property var days: Calendar.visibleDays(Calendar.monthDays(year, month, firstDay, today))
    // A grade ocupa a largura toda do popup: cada coluna, um sétimo dela (no mínimo 40 px).
    readonly property int minCellWidth: 40
    readonly property real cellWidth: grid.width / 7
    readonly property int cellHeight: 34
    property real wheelRest: 0

    function show(delta) {
        const next = Calendar.shiftMonth(view.year, view.month, delta);
        view.year = next.year;
        view.month = next.month;
    }
    function reset() {
        view.year = view.today.getFullYear();
        view.month = view.today.getMonth();
    }
    function goToday() {
        view.reset();
        view.picked(view.today);
    }
    function wheel(delta) {
        view.wheelRest += delta;
        const steps = Math.trunc(view.wheelRest / 120);
        if (steps !== 0) {
            view.wheelRest -= steps * 120;
            view.show(-steps);
        }
    }
    function key(year, month, day) {
        return year + "-" + (month < 9 ? "0" : "") + (month + 1) + "-" + (day < 10 ? "0" : "") + day;
    }

    spacing: style.gap
    focus: true
    Keys.onPressed: function (event) {
        if (event.key === Qt.Key_PageUp || event.key === Qt.Key_PageDown) {
            view.show(event.key === Qt.Key_PageUp ? -1 : 1);
            event.accepted = true;
        } else if (event.key === Qt.Key_Home) {
            view.goToday();
            event.accepted = true;
        }
    }

    component NavButton: Rectangle {
        id: button

        property string glyph: ""
        signal clicked()

        implicitWidth: 26
        implicitHeight: 26
        radius: view.style.radiusSmall
        color: buttonMouse.containsMouse ? view.style.active : "transparent"

        Glyph {
            anchors.centerIn: parent
            width: 16
            height: 16
            name: button.glyph
            color: buttonMouse.containsMouse ? view.style.text : view.style.textSecondary
        }
        MouseArea {
            id: buttonMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: button.clicked()
        }
    }

    RowLayout {
        spacing: view.style.gapTight
        Layout.fillWidth: true

        Text {
            objectName: "monthTitle"
            text: Calendar.capitalize(new Date(view.year, view.month, 1, 12)
                                      .toLocaleDateString(view.locale, S.t("MMMM yyyy")))
            color: view.style.text
            font.family: view.style.uiFamily
            font.pointSize: view.style.uiSize
            font.weight: Font.DemiBold
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Text {
            objectName: "goToday"
            text: S.t("Hoje")
            color: todayMouse.containsMouse ? view.style.text : view.style.textSecondary
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            Layout.rightMargin: view.style.gapTight

            MouseArea {
                id: todayMouse
                anchors.fill: parent
                anchors.margins: -4
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.goToday()
            }
        }
        NavButton {
            objectName: "previous"
            glyph: "chev-left"
            onClicked: view.show(-1)
        }
        NavButton {
            objectName: "next"
            glyph: "chev-right"
            onClicked: view.show(1)
        }
    }

    Grid {
        id: grid
        columns: 7
        // A largura vem do layout (preenche o popup), não do conteúdo, que depende dela.
        Layout.fillWidth: true
        Layout.preferredWidth: 7 * view.minCellWidth

        Repeater {
            model: Calendar.weekOrder(view.firstDay)

            Text {
                required property int index
                required property int modelData

                objectName: "weekday" + index
                width: view.cellWidth
                height: 26
                text: view.locale.dayName(modelData, Locale.NarrowFormat).toUpperCase()
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
            }
        }
        Repeater {
            model: view.days

            Item {
                id: day

                required property int index
                required property var modelData
                readonly property bool chosen: modelData.inMonth
                    && modelData.day === view.selected.getDate() && modelData.month === view.selected.getMonth()
                    && modelData.year === view.selected.getFullYear()
                readonly property bool marked: view.marks[view.key(modelData.year, modelData.month,
                                                                   modelData.day)] === true

                objectName: "day" + index
                width: view.cellWidth
                height: view.cellHeight

                Rectangle {
                    objectName: "box"
                    anchors.centerIn: parent
                    visible: day.modelData.inMonth
                    width: view.cellHeight - 4
                    height: width
                    radius: view.style.radiusSmall
                    color: day.modelData.today ? view.style.accent
                         : dayMouse.containsMouse ? view.style.active : "transparent"
                    border.width: day.chosen && !day.modelData.today ? 1 : 0
                    border.color: view.style.accent
                }
                Text {
                    objectName: "label"
                    anchors.centerIn: parent
                    visible: day.modelData.inMonth
                    text: day.modelData.day
                    color: day.modelData.today ? view.style.textOnAccent : view.style.text
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.uiSize
                    font.weight: day.modelData.today ? Font.DemiBold : Font.Normal
                }
                Rectangle {
                    objectName: "mark"
                    visible: day.modelData.inMonth && day.marked
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 5
                    width: 4
                    height: 4
                    radius: 2
                    color: day.modelData.today ? view.style.textOnAccent : view.style.accent
                }
                MouseArea {
                    id: dayMouse
                    anchors.fill: parent
                    enabled: day.modelData.inMonth
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: view.picked(new Date(day.modelData.year, day.modelData.month, day.modelData.day, 12))
                }
            }
        }
    }
    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: function (event) {
            view.wheel(event.angleDelta.y);
        }
    }
}
