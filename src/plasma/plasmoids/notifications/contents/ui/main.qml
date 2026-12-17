pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.notificationmanager as NotificationManager
import "Notices.js" as Notices
import "Settings.js" as Settings
import "Strings.js" as S

// Sino da barra, à direita do relógio: o histórico de notificações, o Não perturbe e, com a opção
// `notificationPopups`, os avisos de notificação na tela (NotificationPopups.qml).
// As notificações vêm do servidor do Plasma (`org.kde.notificationmanager`, verificado no Plasma
// 6.8.4), comum ao processo: ele se registra no D-Bus assim que existe um modelo de notificações,
// seja o do applet de notificações do Plasma, seja este.
PlasmoidItem {
    id: root

    property date now: new Date()
    readonly property bool quiet: Notices.dndActive(notificationSettings.notificationsInhibitedUntil,
                                                    notificationSettings.notificationsInhibitedByApplication,
                                                    root.now)
    readonly property int unread: history.unreadNotificationsCount

    preferredRepresentation: compactRepresentation
    toolTipMainText: S.t("Notificações")
    toolTipSubText: root.quiet ? S.t("Não perturbe")
        : root.unread === 1 ? S.t("1 nova") : root.unread > 1 ? S.t("%1 novas").arg(root.unread) : ""

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: S.t("Configurações de notificações…")
            icon.name: "configure"
            onTriggered: root.openSettings()
        }
    ]

    // As novas ficam marcadas enquanto o histórico está aberto; ao fechar, contam como lidas
    // (a hora fica no modelo do Plasma, comum a todo o processo).
    onExpandedChanged: {
        root.now = new Date();
        if (!root.expanded) {
            history.lastRead = root.now;
        } else if (popupsLoader.item) {
            (popupsLoader.item as NotificationPopups).hideSummary();
        }
    }

    function toggleQuiet() {
        root.now = new Date();
        Notices.toggleQuiet(notificationSettings, root.now);
    }
    function openSettings() {
        launcher.connectSource(Settings.command("kcm_notifications"));
        root.expanded = false;
    }

    Timer {
        // Com o histórico aberto, um tique por segundo ("Há 1 min" muda na hora); fechado, a hora só
        // serve para o fim do Não perturbe, e um tique a cada 10 s basta (o processo acorda menos).
        // Um tique curto, e não um alarme para o próximo minuto, acerta a hora logo depois de
        // suspender. `now` só muda por minuto.
        interval: root.expanded ? 1000 : 10000
        running: true
        repeat: true
        onTriggered: {
            const time = new Date();
            if (Math.floor(time.getTime() / 60000) !== Math.floor(root.now.getTime() / 60000)) {
                root.now = time;
            }
        }
    }

    NotificationManager.Settings {
        id: notificationSettings
        live: true
    }
    NotificationHistory {
        id: history
        settings: notificationSettings
    }
    Loader {
        id: popupsLoader
        active: Plasmoid.configuration.notificationPopups // qmllint disable missing-property
        sourceComponent: NotificationPopups {
            settings: notificationSettings
            // Fora de um painel (plasmawindowed) só existe a representação cheia.
            anchor: root.compactRepresentationItem ?? root.fullRepresentationItem
            suppressed: root.expanded
            now: root.now
        }
    }
    Plasma5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: function (source) {
            disconnectSource(source);
        }
    }

    compactRepresentation: BellView {
        open: root.expanded
        unread: root.unread > 0
        quiet: root.quiet
        onClicked: root.expanded = !root.expanded
        onMiddleClicked: root.toggleQuiet()
    }
    fullRepresentation: NotificationsView {
        notifications: history
        now: root.now
        quiet: root.quiet
        lastRead: history.lastRead
        unreadCount: root.unread
        onOpened: function (row) {
            history.open(row);
            root.expanded = false;
        }
        onDismissed: function (row) {
            history.dismiss(row);
        }
        onActionInvoked: function (row, name) {
            history.act(row, name);
            root.expanded = false;
        }
        onClearRequested: history.clearAll()
        onQuietToggled: root.toggleQuiet()
        onReadAllRequested: history.lastRead = new Date()
        Layout.preferredWidth: 360
        Layout.preferredHeight: 440
    }
}
