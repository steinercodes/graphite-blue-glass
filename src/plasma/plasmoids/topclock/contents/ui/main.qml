pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.workspace.dbus as DBus
import "Agenda.js" as Agenda
import "Strings.js" as S

// Data e hora da barra. O popup tem a hora com segundos, um calendário próprio, a agenda de
// lembretes do Matiz e um rodapé com o clima e a hora UTC. As notificações ficam no sino
// (org.graphiteblue.notifications).
// Lembretes: gravados na configuração do widget (`reminders`); na hora marcada, viram uma
// notificação pelo D-Bus da sessão (org.freedesktop.Notifications), como a de qualquer app.
// Clima: o motor de clima do Plasma, com a fonte do widget de Clima (`weatherSource`, que
// `matiz-install layout tray` copia dele quando ele já tem uma cidade); sem fonte, só a cidade do
// fuso horário (motor "time", "Timezone City",
// verificado no Plasma 6.8.4).
PlasmoidItem {
    id: root

    // A hora da barra muda por minuto; a do popup, por segundo, só com ele aberto.
    property date now: new Date()
    property date today: new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12)
    property date seconds: new Date()
    readonly property var reminders: Plasmoid.configuration.reminders // qmllint disable missing-property
    readonly property string weatherSource: Plasmoid.configuration.weatherSource // qmllint disable missing-property
    readonly property bool imperial: Qt.locale().measurementSystem === Locale.ImperialUSSystem
    property var weatherData: null
    property string zoneCity: ""

    preferredRepresentation: compactRepresentation
    toolTipMainText: now.toLocaleDateString(Qt.locale(), Locale.LongFormat)

    // Um lembrete do minuto atual, marcado depois do tique desse minuto, toca na hora.
    function saveReminders(list) {
        const late = Agenda.justDue(root.reminders, list, root.now);
        Plasmoid.configuration.reminders = list; // qmllint disable missing-property
        root.ring(late, root.now);
    }
    // Toca os lembretes e grava até quando tocou: com o Plasma fechado, os que vencerem tocam
    // quando ele voltar. A hora só é gravada quando algo toca (e na primeira vez), não a cada
    // minuto: o arquivo de configuração não é reescrito à toa.
    function ring(list, until) {
        list.forEach(root.notify);
        if (list.length > 0) {
            Plasmoid.configuration.remindersChecked = until.toISOString(); // qmllint disable missing-property
        }
    }
    // Um lembrete vira notificação; o servidor do Plasma a guarda no histórico como as dos apps.
    // Formas verificadas no Plasma 6.8.4: com `signature`, o módulo D-Bus manda a mensagem sem
    // argumentos; sem ela, a lista vazia vira `as` e o dicionário, `a{sv}`, com o valor cru (um
    // DBus.variant dentro dele não chega). Sem `desktop-entry`, o histórico do Plasma esconde a
    // notificação (`@other` na lista de apps fora do histórico); a do Plasma é a do processo.
    function notify(entry) {
        DBus.SessionBus.asyncCall({
            service: "org.freedesktop.Notifications",
            path: "/org/freedesktop/Notifications",
            iface: "org.freedesktop.Notifications",
            member: "Notify",
            arguments: [new DBus.string(S.t("Lembrete")), new DBus.uint32(0), new DBus.string("appointment-soon"),
                new DBus.string(entry.title), new DBus.string(Agenda.sameDay(entry.when, new Date())
                    ? S.t("Hoje, %1").arg(entry.time)
                    : entry.when.toLocaleDateString(Qt.locale(), Locale.ShortFormat) + ", " + entry.time), [],
                new DBus.dict({ "desktop-entry": "org.kde.plasmashell" }), new DBus.int32(-1)]
        });
    }

    onExpandedChanged: root.seconds = new Date()
    // Os lembretes que venceram com o Plasma fechado (até KEEP_DAYS atrás); na primeira vez, ou com
    // a marca no futuro (o relógio voltou), só marca a hora.
    Component.onCompleted: {
        const checked = new Date(String(Plasmoid.configuration.remindersChecked)); // qmllint disable missing-property
        if (isNaN(checked.getTime()) || checked.getTime() > root.now.getTime()) {
            Plasmoid.configuration.remindersChecked = root.now.toISOString(); // qmllint disable missing-property
        } else if (checked.getTime() < root.now.getTime()) {
            root.ring(Agenda.missed(root.reminders, checked, root.now), root.now);
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        // O tique de 1 s acerta a hora logo depois de suspender, mas a da barra só muda por
        // minuto: trocar `now` a cada segundo redesenharia a barra 86 400 vezes por dia.
        onTriggered: {
            const time = new Date();
            if (root.expanded) {
                root.seconds = time;
            }
            if (Math.floor(time.getTime() / 60000) === Math.floor(root.now.getTime() / 60000)) {
                return;
            }
            // Os lembretes que venceram desde o último minuto visto (depois de suspender, todos
            // os do intervalo).
            root.ring(Agenda.due(root.reminders, root.now, time), time);
            root.now = time;
            if (time.toDateString() !== root.today.toDateString()) {
                root.today = new Date(time.getFullYear(), time.getMonth(), time.getDate(), 12);
            }
        }
    }

    WeatherData {
        id: parser
    }
    Plasma5Support.DataSource {
        engine: "weather"
        interval: 30 * 60 * 1000
        connectedSources: root.weatherSource.length > 0 ? [root.weatherSource] : []
        onNewData: function (source, data) {
            if (source === root.weatherSource) {
                root.weatherData = data;
            }
        }
    }
    onWeatherSourceChanged: root.weatherData = null
    Plasma5Support.DataSource {
        engine: "time"
        connectedSources: ["Local"]
        interval: 60 * 60 * 1000
        onNewData: function (source, data) {
            root.zoneCity = String(data["Timezone City"] || "").replace(/_/g, " ");
        }
    }

    compactRepresentation: TopClockView {
        now: root.now
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        Layout.minimumWidth: implicitWidth
    }
    fullRepresentation: ClockPanel {
        id: panel

        readonly property var report: parser.summary(root.weatherData, root.imperial)

        now: root.seconds
        today: root.today
        reminders: root.reminders
        place: report && report.place.length > 0 ? report.place : root.zoneCity
        temperature: report ? report.temperature : NaN
        imperial: root.imperial
        onRemindersEdited: function (list) {
            root.saveReminders(list);
        }
        Layout.preferredWidth: 330
        Layout.minimumHeight: implicitHeight
        Layout.maximumHeight: implicitHeight

        // Ao abrir: o mês e o dia de hoje.
        Connections {
            target: root
            function onExpandedChanged() {
                if (root.expanded) {
                    panel.reset();
                }
            }
        }
    }
}
