import QtQuick
import org.kde.notificationmanager as NotificationManager

// O histórico de notificações com as mesmas regras do histórico do Plasma: sem trabalhos (cópias de
// arquivos), sem os apps que a pessoa tirou do histórico e, salvo escolha dela, sem as de prioridade
// baixa. Os dados vêm do servidor do Plasma, no mesmo processo (verificado no Plasma 6.8.4).
NotificationManager.Notifications {
    id: history

    required property NotificationManager.Settings settings

    limit: 50
    showExpired: true
    showDismissed: true
    showAddedDuringInhibition: true
    showJobs: false
    showNotifications: true
    sortMode: NotificationManager.Notifications.SortByDate
    sortOrder: Qt.DescendingOrder
    groupMode: NotificationManager.Notifications.GroupDisabled
    blacklistedDesktopEntries: settings.historyBlacklistedApplications
    blacklistedNotifyRcNames: settings.historyBlacklistedServices
    urgencies: settings.lowPriorityHistory
        ? NotificationManager.Notifications.LowUrgency | NotificationManager.Notifications.NormalUrgency
          | NotificationManager.Notifications.CriticalUrgency
        : NotificationManager.Notifications.NormalUrgency | NotificationManager.Notifications.CriticalUrgency

    function dismiss(row) {
        history.close(history.index(row, 0));
    }
    function open(row) {
        history.invokeDefaultAction(history.index(row, 0), NotificationManager.Notifications.Close);
    }
    function act(row, name) {
        history.invokeAction(history.index(row, 0), name, NotificationManager.Notifications.Close);
    }
    // Limpar: o histórico guardado e as que ainda estão na tela, como o X de cada uma.
    function clearAll() {
        history.clear(NotificationManager.Notifications.ClearExpired);
        for (let row = history.count - 1; row >= 0; row--) {
            const index = history.index(row, 0);
            if (history.data(index, NotificationManager.Notifications.ClosableRole) !== false) {
                history.close(index);
            }
        }
    }
}
