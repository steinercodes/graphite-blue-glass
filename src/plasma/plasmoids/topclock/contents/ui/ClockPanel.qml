pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Agenda.js" as Agenda
import "Calendar.js" as Calendar
import "Strings.js" as S

// Popup do relógio: o dia da semana, a data por extenso e a hora com segundos em cima; o
// calendário; a agenda do dia escolhido; e um rodapé com a cidade, a temperatura e a hora UTC.
// Não conhece o Plasma: recebe a hora, os lembretes gravados e o clima, e avisa por sinais.
ColumnLayout {
    id: view

    // Hora mostrada, com segundos (quem usa a atualiza a cada segundo com o popup aberto).
    property date now: new Date()
    // O dia de hoje, que só muda na virada do dia: a grade do calendário depende dele, e não da
    // hora com segundos, para não ser refeita a cada segundo.
    property date today: new Date()
    property var locale: Qt.locale()
    // Lembretes gravados ("aaaa-mm-ddThh:mm|título").
    property var reminders: []
    // Rodapé: lugar e temperatura (NaN sem clima), com a unidade.
    property string place: ""
    property real temperature: NaN
    property bool imperial: false
    property date selected: today
    signal remindersEdited(var reminders)

    readonly property Style style: Style {}
    readonly property var dayEntries: Agenda.forDay(view.reminders, view.selected)

    // Ao abrir: o mês e o dia de hoje.
    function reset() {
        view.selected = view.today;
        calendar.reset();
        agenda.finishEditing();
        calendar.forceActiveFocus();
    }
    function addReminder(time, title) {
        const list = Agenda.add(view.reminders, view.selected, time, title, view.now);
        if (list === null) {
            agenda.timeInvalid = true;
            return;
        }
        agenda.finishEditing();
        view.remindersEdited(list);
    }
    function footerText() {
        const temperature = isNaN(view.temperature) ? ""
            : Math.round(view.temperature) + (view.imperial ? "°F" : "°C");
        return [view.place, temperature].filter(function (part) {
            return part.length > 0;
        }).join(" · ");
    }
    function utcText() {
        return "UTC " + view.now.toISOString().slice(11, 16);
    }

    spacing: 0

    component Separator: Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        Layout.topMargin: view.style.gapWide
        Layout.bottomMargin: view.style.gapWide
    }

    RowLayout {
        objectName: "heading"
        spacing: view.style.gap
        Layout.fillWidth: true

        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true

            Text {
                objectName: "weekday"
                text: Calendar.capitalize(view.now.toLocaleDateString(view.locale, "dddd"))
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.smallSize
            }
            Text {
                objectName: "date"
                // Padrão de data do Qt (QLocale::toString): cada idioma traduz o seu.
                text: Calendar.titleCase(view.now.toLocaleDateString(view.locale, S.t("d 'de' MMMM 'de' yyyy")))
                color: view.style.text
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize + 3
                font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
        Text {
            objectName: "time"
            text: view.now.toLocaleTimeString(view.locale, "HH:mm:ss")
            color: view.style.accent
            font.family: view.style.monoFamily
            font.pointSize: view.style.uiSize + 6
            Layout.alignment: Qt.AlignBottom
        }
    }

    Separator {}

    CalendarView {
        id: calendar
        today: view.today
        selected: view.selected
        marks: Agenda.marked(view.reminders)
        locale: view.locale
        onPicked: function (day) {
            view.selected = day;
        }
        Layout.fillWidth: true
    }

    Separator {}

    AgendaView {
        id: agenda
        day: view.selected
        entries: view.dayEntries
        locale: view.locale
        onAdded: function (time, title) {
            view.addReminder(time, title);
        }
        onRemoved: function (raw) {
            view.remindersEdited(Agenda.remove(view.reminders, raw));
        }
        Layout.fillWidth: true
    }

    Separator {}

    RowLayout {
        objectName: "footer"
        spacing: view.style.gap
        Layout.fillWidth: true

        // Texto puro: o lugar vem do motor de clima.
        Text {
            objectName: "place"
            text: view.footerText()
            textFormat: Text.PlainText
            color: view.style.textMuted
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Text {
            objectName: "utc"
            text: view.utcText()
            color: view.style.textMuted
            font.family: view.style.monoFamily
            font.pointSize: view.style.smallSize
        }
    }
}
