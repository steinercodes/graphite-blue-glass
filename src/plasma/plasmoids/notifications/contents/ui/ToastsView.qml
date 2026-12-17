pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "Notices.js" as Notices
import "Strings.js" as S

// Os avisos de notificação na tela, empilhados embaixo do sino: o mais novo em cima, até
// `maximum` de uma vez. Cada cartão some sozinho depois do seu tempo, que para enquanto o mouse
// está em cima; trabalhos (cópia de arquivos) mostram o andamento. Não conhece o Plasma: recebe um
// modelo com os papéis do `org.kde.notificationmanager` (`summary`, `body`, `applicationName`,
// `applicationIconName`, `iconName`, `image`, `hasDefaultAction`, `closable`, `timeout`, `urls`,
// `type`, `jobState`, `percentage`, `suspendable`, `killable`, `actionNames`, `actionLabels`)
// e avisa por sinais, com o número da linha.
ColumnLayout {
    id: view

    property var notifications: null
    property int maximum: 4
    // Tempo padrão de um aviso (configuração do Plasma), para quem não pede um tempo próprio.
    property int defaultTimeout: 5000
    // Trabalhos em andamento ficam na tela até terminar.
    property bool permanentJobs: true

    signal opened(int row)
    signal hidden(int row)
    signal closed(int row)
    signal expired(int row)
    signal actionInvoked(int row, string name)
    signal hoverEntered(int row)
    signal suspendRequested(int row)
    signal resumeRequested(int row)
    signal killRequested(int row)

    readonly property Style style: Style {}
    // Valores do notificationmanager (Notifications::Type e JobState).
    readonly property int jobType: 2
    readonly property int jobRunning: 1
    readonly property int jobSuspended: 2
    readonly property int jobStopped: 0

    // Tempo do aviso: o do app, o padrão (mais 5 s com arquivos, para dar tempo de usá-los) ou
    // nenhum (0): avisos persistentes e trabalhos em andamento.
    function timeoutFor(timeout, type, jobState, urlCount) {
        if (type === view.jobType && jobState !== view.jobStopped) {
            return view.permanentJobs ? 0 : view.defaultTimeout;
        }
        if (timeout === -1 || type === view.jobType) {
            return view.defaultTimeout + (urlCount > 0 ? 5000 : 0);
        }
        return Math.max(0, timeout);
    }

    width: 360
    spacing: style.gap

    Repeater {
        id: cards
        model: view.notifications

        delegate: Rectangle {
            id: card

            required property int index
            required property var model
            readonly property bool job: model.type === view.jobType
            readonly property var actionNames: model.actionNames ?? []
            readonly property var actionLabels: model.actionLabels ?? []
            readonly property int timeout: view.timeoutFor(Number(model.timeout ?? -1), Number(model.type ?? 1),
                                                           Number(model.jobState ?? 0),
                                                           model.urls ? model.urls.length : 0)

            function open() {
                if (card.model.hasDefaultAction === true) {
                    view.opened(card.index);
                } else {
                    view.hidden(card.index);
                }
            }

            objectName: "toast" + index
            visible: index < view.maximum
            implicitHeight: content.implicitHeight + 2 * view.style.cardPadding
            radius: view.style.radiusLarge
            color: view.style.window
            border.color: view.style.borderStrong
            Layout.fillWidth: true

            Timer {
                id: timer
                objectName: "timer"
                interval: Math.max(1, card.timeout)
                running: card.timeout > 0 && card.visible && !mouse.containsMouse && !closeMouse.containsMouse
                onTriggered: view.expired(card.index)
            }
            // O app atualizou o aviso no lugar (`notify-send -r`, um player, um andamento): o tempo
            // recomeça, como no applet do Plasma.
            readonly property var updated: card.model.updated
            onUpdatedChanged: {
                if (timer.running) {
                    timer.restart();
                }
            }

            ColumnLayout {
                id: content
                anchors.fill: parent
                anchors.margins: view.style.cardPadding
                spacing: view.style.gap

                RowLayout {
                    spacing: view.style.gap
                    Layout.fillWidth: true

                    Kirigami.Icon {
                        source: card.model.image ? card.model.image
                              : Notices.iconSource(card.model.iconName,
                                                   Notices.iconSource(card.model.applicationIconName,
                                                                      "preferences-desktop-notification"))
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 32
                        Layout.alignment: Qt.AlignTop
                    }
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true

                        RowLayout {
                            spacing: view.style.gapTight
                            Layout.fillWidth: true

                            // Texto puro: tudo o que vem de uma notificação é de fora.
                            Text {
                                text: card.model.applicationName ?? ""
                                textFormat: Text.PlainText
                                color: view.style.textMuted
                                font.family: view.style.uiFamily
                                font.pointSize: view.style.smallSize
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            Item {
                                objectName: "close"
                                visible: card.model.closable !== false
                                Layout.preferredWidth: 18
                                Layout.preferredHeight: 18

                                Rectangle {
                                    anchors.fill: parent
                                    radius: width / 2
                                    color: closeMouse.containsMouse ? view.style.active : "transparent"
                                }
                                Glyph {
                                    anchors.centerIn: parent
                                    width: 12
                                    height: 12
                                    name: "close"
                                    color: closeMouse.containsMouse ? view.style.text : view.style.textSecondary
                                }
                                MouseArea {
                                    id: closeMouse
                                    anchors.fill: parent
                                    anchors.margins: -4
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: view.closed(card.index)
                                }
                            }
                        }
                        Text {
                            objectName: "summary"
                            text: Notices.plain(card.model.summary)
                            textFormat: Text.PlainText
                            visible: text.length > 0
                            color: view.style.text
                            font.family: view.style.uiFamily
                            font.pointSize: view.style.uiSize
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Text {
                            objectName: "body"
                            text: Notices.plain(card.model.body)
                            textFormat: Text.PlainText
                            visible: text.length > 0
                            color: view.style.textSecondary
                            font.family: view.style.uiFamily
                            font.pointSize: view.style.uiSize
                            wrapMode: Text.Wrap
                            maximumLineCount: 4
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }
                }

                // Andamento de um trabalho: barra, percentual e os botões de pausar e cancelar.
                RowLayout {
                    objectName: "job"
                    visible: card.job && card.model.jobState !== view.jobStopped
                    spacing: view.style.gap
                    Layout.fillWidth: true

                    Rectangle {
                        radius: 3
                        color: view.style.input
                        implicitHeight: 6
                        Layout.fillWidth: true

                        Rectangle {
                            objectName: "progress"
                            width: parent.width * Math.max(0, Math.min(100, Number(card.model.percentage ?? 0))) / 100
                            height: parent.height
                            radius: parent.radius
                            color: card.model.jobState === view.jobSuspended ? view.style.textMuted : view.style.accent
                        }
                    }
                    Text {
                        text: S.t("%1%").arg(Math.round(Number(card.model.percentage ?? 0)))
                        color: view.style.textSecondary
                        font.family: view.style.uiFamily
                        font.pointSize: view.style.smallSize
                    }
                    ToastButton {
                        visible: card.model.suspendable === true
                        glyph: card.model.jobState === view.jobSuspended ? "play" : "pause"
                        onClicked: card.model.jobState === view.jobSuspended ? view.resumeRequested(card.index)
                                                                              : view.suspendRequested(card.index)
                    }
                    ToastButton {
                        visible: card.model.killable === true
                        glyph: "close"
                        onClicked: view.killRequested(card.index)
                    }
                }

                // Ações do app (até três), como botões.
                RowLayout {
                    objectName: "actions"
                    visible: card.actionNames.length > 0
                    spacing: view.style.gapTight
                    Layout.fillWidth: true

                    Repeater {
                        model: Math.min(3, card.actionNames.length)

                        Rectangle {
                            id: action

                            required property int index

                            objectName: "action" + index
                            radius: view.style.radiusSmall
                            color: actionMouse.containsMouse ? view.style.active : view.style.cardRaised
                            border.color: view.style.borderSubtle
                            implicitHeight: 28
                            Layout.fillWidth: true

                            Text {
                                anchors.fill: parent
                                anchors.leftMargin: view.style.gap
                                anchors.rightMargin: view.style.gap
                                text: Notices.plain(card.actionLabels[action.index] ?? "")
                                textFormat: Text.PlainText
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                color: view.style.text
                                font.family: view.style.uiFamily
                                font.pointSize: view.style.uiSize
                                elide: Text.ElideRight
                            }
                            MouseArea {
                                id: actionMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: view.actionInvoked(card.index, String(card.actionNames[action.index]))
                            }
                        }
                    }
                }
            }
            // Embaixo dos botões, que ficam por cima e levam o clique deles.
            MouseArea {
                id: mouse
                anchors.fill: parent
                z: -1
                hoverEnabled: true
                cursorShape: card.model.hasDefaultAction === true ? Qt.PointingHandCursor : Qt.ArrowCursor
                onContainsMouseChanged: {
                    if (containsMouse) {
                        view.hoverEntered(card.index);
                    }
                }
                onClicked: card.open()
            }
        }
    }

    component ToastButton: Rectangle {
        id: button

        property string glyph: ""
        signal clicked()

        implicitWidth: 24
        implicitHeight: 24
        radius: width / 2
        color: buttonMouse.containsMouse ? view.style.active : "transparent"

        Glyph {
            anchors.centerIn: parent
            width: 14
            height: 14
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
}
