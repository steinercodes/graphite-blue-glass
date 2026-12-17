pragma ComponentBehavior: Bound

import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.notificationmanager as NotificationManager
import org.kde.plasma.private.volume as Volume
import "Notices.js" as Notices

// Os avisos de notificação do Matiz, no lugar dos do applet de notificações do Plasma (que vive
// na bandeja do Plasma): um cartão por notificação, empilhados embaixo do sino da barra. As regras são
// as do applet, lidas no Plasma 6.8.4 (Globals.qml): quais avisos aparecem (urgência, listas de
// bloqueio e de exceção, Não perturbe), quem cuida do tempo de cada um, o som, o resumo do que
// chegou durante o Não perturbe e o estado de inibição avisado ao servidor. Basta existir um
// modelo de notificações no processo para o servidor (org.freedesktop.Notifications e o de
// trabalhos, org.kde.JobViewServer) se registrar no D-Bus. Só um dono de avisos pode existir:
// por isso este objeto só é criado com a opção `notificationPopups`, que o layout e o `layout tray`
// ligam em um sino só, e só quando nenhum applet de notificações do Plasma (nem bandeja que o
// carregue) sobra em painéis e áreas de trabalho.
Item {
    id: popups

    required property NotificationManager.Settings settings
    // Sino da barra: os avisos aparecem embaixo dele.
    property Item anchor: null
    // Histórico aberto: os avisos saem da frente (ele já mostra tudo).
    property bool suppressed: false
    property date now: new Date()

    readonly property bool inhibited: Notices.dndActive(settings.notificationsInhibitedUntil,
                                                        settings.notificationsInhibitedByApplication, now)
        || (settings.inhibitNotificationsWhenFullscreen && settings.fullscreenFocused)
        || (settings.inhibitNotificationsWhenScreensMirrored && settings.screensMirrored)
    // Fluxo de som dos eventos (sons de notificação), calado durante o Não perturbe.
    property EventStream eventStream: null

    component PopupEntry: QtObject {
        required property string notificationId
        required property int type
        required property string desktopEntry
        required property string notifyRcName
    }
    component EventStream: QtObject {
        required property var model
        readonly property string name: model.Name
        readonly property bool muted: model.Muted

        function mute() {
            model.Muted = true;
        }
        function unmute() {
            model.Muted = false;
        }
    }

    // O histórico abriu: o resumo do Não perturbe já foi visto ali.
    function hideSummary() {
        popupModel.hideInhibitionSummary();
    }
    function at(row) {
        return popupModel.index(row, 0);
    }

    // Como no applet: o servidor sabe da inibição antes do resumo, para o resumo não contar como
    // chegado durante ela; o som dos eventos é calado só se estava ligado, e volta só se foi
    // calado aqui.
    onInhibitedChanged: {
        NotificationManager.Server.inhibited = inhibited;
        if (!inhibited) {
            const urgency = settings.lowPriorityHistory ? NotificationManager.Notifications.LowUrgency
                                                        : NotificationManager.Notifications.NormalUrgency;
            popupModel.showInhibitionSummary(urgency, settings.historyBlacklistedApplications,
                                             settings.historyBlacklistedServices);
        }
        const stream = popups.eventStream;
        if (!stream) {
            return;
        }
        if (inhibited) {
            if (!stream.muted) {
                settings.notificationSoundsInhibited = true;
                stream.mute();
            }
        } else {
            if (settings.notificationSoundsInhibited) {
                stream.unmute();
            }
            settings.notificationSoundsInhibited = false;
        }
        settings.save();
    }
    Component.onCompleted: {
        NotificationManager.Server.inhibited = inhibited;
        popups.sync();
    }
    // A opção desligada com o Plasma rodando: este dono de avisos sai sem deixar o servidor inibido,
    // o som dos eventos calado ou um aviso sem tempo contando (o cartão contava o tempo dele). Ao
    // fechar o Plasma (a opção continua ligada), nada muda: o som calado e a marca de que foi
    // calado aqui ficam gravados para a próxima sessão, como no applet do Plasma.
    Component.onDestruction: {
        if (Plasmoid.configuration.notificationPopups) { // qmllint disable missing-property
            return;
        }
        for (let i = 0; i < entries.count; i++) {
            const entry = entries.objectAt(i) as PopupEntry;
            if (entry) {
                popupModel.startTimeout(entry.notificationId);
            }
        }
        if (!inhibited) {
            return;
        }
        NotificationManager.Server.inhibited = false;
        if (popups.eventStream && settings.notificationSoundsInhibited) {
            popups.eventStream.unmute();
            settings.notificationSoundsInhibited = false;
            settings.save();
        }
    }

    NotificationManager.Notifications {
        id: popupModel
        limit: 8
        showExpired: false
        showDismissed: false
        showAddedDuringInhibition: false
        blacklistedDesktopEntries: popups.settings.popupBlacklistedApplications
        blacklistedNotifyRcNames: popups.settings.popupBlacklistedServices
        whitelistedDesktopEntries: popups.inhibited ? popups.settings.doNotDisturbPopupWhitelistedApplications : []
        whitelistedNotifyRcNames: popups.inhibited ? popups.settings.doNotDisturbPopupWhitelistedServices : []
        showJobs: popups.settings.jobsInNotifications
        sortMode: NotificationManager.Notifications.SortByTypeAndUrgency
        sortOrder: Qt.AscendingOrder
        groupMode: NotificationManager.Notifications.GroupDisabled
        window: popups.anchor ? popups.anchor.Window.window : null
        urgencies: {
            let urgencies = 0;
            if (!popups.inhibited || popups.settings.criticalPopupsInDoNotDisturbMode) {
                urgencies |= NotificationManager.Notifications.CriticalUrgency;
            }
            if (!popups.inhibited) {
                urgencies |= NotificationManager.Notifications.NormalUrgency;
            }
            if (!popups.inhibited && popups.settings.lowPriorityPopups) {
                urgencies |= NotificationManager.Notifications.LowUrgency;
            }
            return urgencies;
        }
    }

    // Cada aviso que entra: o tempo passa a ser contado pelo cartão, o som (se o app pediu) toca e
    // o app entra na lista das configurações de notificação. Um aviso que sai antes da hora (filtro
    // mudou) devolve a contagem do tempo ao modelo.
    Instantiator {
        id: entries
        model: popupModel
        delegate: PopupEntry {}
        onObjectAdded: function (index, object) {
            const entry = object as PopupEntry;
            if (entry.type === NotificationManager.Notifications.NotificationType && entry.desktopEntry.length > 0
                    && entry.notifyRcName.length === 0) {
                popups.settings.registerKnownApplication(entry.desktopEntry);
                popups.settings.save();
            }
            popupModel.stopTimeout(popups.at(index));
            popupModel.playSoundHint(popups.at(index));
            // Mostrado durante o Não perturbe (crítico ou de um app liberado): não entra no resumo do
            // que chegou escondido, como no applet do Plasma.
            if (popups.inhibited) {
                popupModel.setData(popups.at(index), false, NotificationManager.Notifications.WasAddedDuringInhibitionRole);
            }
        }
        onObjectRemoved: function (index, object) {
            popupModel.startTimeout((object as PopupEntry).notificationId);
        }
    }

    Instantiator {
        model: Volume.StreamRestoreModel {}
        delegate: EventStream {}
        onObjectAdded: function (index, object) {
            const stream = object as EventStream;
            if (stream.name === "sink-input-by-media-role:event") {
                popups.eventStream = stream;
            }
        }
        onObjectRemoved: function (index, object) {
            if (popups.eventStream === object) {
                popups.eventStream = null;
            }
        }
    }

    // Calculado na hora, nos sinais de linhas do modelo: um vínculo com `popupModel.count` não
    // reavaliou quando um aviso chegou depois de os anteriores expirarem (Plasma 6.8.4, KWin aninhado).
    function wanted() {
        return popups.anchor !== null && !popups.suppressed && popupModel.rowCount() > 0;
    }
    function sync() {
        dialog.visible = popups.wanted();
    }
    // O Dialog se esconde sozinho às vezes; com avisos ainda na fila (um trabalho em andamento, um
    // aviso crítico), ele volta logo, sem esperar o próximo aviso. A espera evita um vaivém se ele
    // insistir em sumir.
    Timer {
        id: reshow
        interval: 500
        onTriggered: popups.sync()
    }
    onAnchorChanged: popups.sync()
    onSuppressedChanged: popups.sync()
    Connections {
        target: popupModel
        function onRowsInserted() {
            popups.sync();
        }
        function onRowsRemoved() {
            popups.sync();
        }
        function onModelReset() {
            popups.sync();
        }
    }

    PlasmaCore.Dialog {
        id: dialog
        type: PlasmaCore.Dialog.Notification
        flags: Qt.WindowDoesNotAcceptFocus | Qt.WindowStaysOnTopHint
        location: Plasmoid.location
        backgroundHints: PlasmaCore.Dialog.NoBackground
        visualParent: popups.anchor
        onVisibleChanged: {
            if (!visible && popups.wanted()) {
                reshow.restart();
            }
        }
        // A visibilidade vem de sync(), não de um vínculo: o Dialog se esconde sozinho (visto no
        // Plasma 6.8.4, num KWin aninhado), e depois disso um vínculo não o mostrava mais.
        // Nunca com altura zero: o Wayland recusa a janela ("invalid window geometry size") e
        // derruba o processo. Os cartões só têm altura depois do primeiro layout, e o layout só
        // acontece com a janela visível: a visibilidade não pode esperar por ele (travaria os avisos
        // escondidos), e a altura mínima de 1 px cobre o primeiro quadro.
        visible: false

        // Uma folga transparente em cima e à direita: o Plasma encosta a janela na barra e no canto
        // da tela, e os cartões ficariam colados neles.
        mainItem: Item {
            id: frame

            readonly property Style style: Style {}

            width: toasts.width + frame.style.gap
            height: Math.max(1, toasts.implicitHeight) + frame.style.gap

            ToastsView {
                id: toasts
                y: frame.style.gap
                notifications: popupModel
                defaultTimeout: popups.settings.popupTimeout
                permanentJobs: popups.settings.permanentJobPopups

                // Com o app avisado, o aviso fecha, menos os residentes, que ficam até o app tirar.
                onOpened: function (row) {
                    popupModel.invokeDefaultAction(popups.at(row), popupModel.data(popups.at(row),
                        NotificationManager.Notifications.ResidentRole) === true
                        ? NotificationManager.Notifications.None : NotificationManager.Notifications.Close);
                }
                onActionInvoked: function (row, name) {
                    popupModel.invokeAction(popups.at(row), name, popupModel.data(popups.at(row),
                        NotificationManager.Notifications.ResidentRole) === true
                        ? NotificationManager.Notifications.None : NotificationManager.Notifications.Close);
                }
                onHidden: function (row) {
                    popupModel.setData(popups.at(row), true, NotificationManager.Notifications.ExpiredRole);
                }
                onClosed: function (row) {
                    popupModel.close(popups.at(row));
                }
                onHoverEntered: function (row) {
                    popupModel.setData(popups.at(row), true, NotificationManager.Notifications.ReadRole);
                }
                // Residentes e avisos com ações (menos os transitórios) só saem da tela e continuam
                // usáveis no histórico; os outros expiram de vez.
                onExpired: function (row) {
                    const index = popups.at(row);
                    const keep = popupModel.data(index, NotificationManager.Notifications.ResidentRole) === true
                        || ((popupModel.data(index, NotificationManager.Notifications.HasDefaultActionRole) === true
                             || (popupModel.data(index, NotificationManager.Notifications.ActionNamesRole) || []).length > 0)
                            && popupModel.data(index, NotificationManager.Notifications.TransientRole) !== true);
                    if (keep) {
                        popupModel.setData(index, true, NotificationManager.Notifications.ExpiredRole);
                    } else {
                        popupModel.expire(index);
                    }
                }
                onSuspendRequested: function (row) {
                    popupModel.suspendJob(popups.at(row));
                }
                onResumeRequested: function (row) {
                    popupModel.resumeJob(popups.at(row));
                }
                onKillRequested: function (row) {
                    popupModel.killJob(popups.at(row));
                }
            }
        }
    }
}
