pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Notices.js" as Notices
import "Strings.js" as S

// Histórico do sino: "Notificações · 2 novas", com o Não perturbe, marcar todas como lidas e
// limpar no cabeçalho; embaixo, a mais nova primeiro, um cartão por notificação com o ponto de
// nova, o app, a hora relativa, o título, o texto e os botões de ação do app.
// Não conhece o Plasma: recebe um modelo com os papéis do `org.kde.notificationmanager`
// (`summary`, `body`, `applicationName`, `created`, `hasDefaultAction`, `closable`,
// `actionNames`, `actionLabels`) e avisa por sinais, com o número da linha.
ColumnLayout {
    id: view

    property var notifications: null
    property date now: new Date()
    property bool quiet: false
    // Hora da última leitura: as criadas depois dela são novas.
    property date lastRead: new Date(NaN)
    property int unreadCount: 0

    signal opened(int row)
    signal dismissed(int row)
    signal actionInvoked(int row, string name)
    signal clearRequested()
    signal quietToggled()
    signal readAllRequested()

    readonly property Style style: Style {}
    readonly property int count: list.count
    property var locale: Qt.locale()

    // "Agora", "Há 12 min", "14:05" (hoje) ou a data curta.
    function ago(created) {
        if (!(created instanceof Date) || isNaN(created.getTime())) {
            return "";
        }
        const minutes = Math.floor((view.now.getTime() - created.getTime()) / 60000);
        if (minutes < 1) {
            return S.t("Agora");
        }
        if (minutes < 60) {
            return S.t("Há %1 min").arg(minutes);
        }
        if (created.toDateString() === view.now.toDateString()) {
            return created.toLocaleTimeString(view.locale, "HH:mm");
        }
        return created.toLocaleDateString(view.locale, Locale.ShortFormat);
    }
    // Nova pela mesma regra da contagem do Plasma (unreadNotificationsCount), para a marca de cada
    // uma bater com o "N novas" e com o ponto do sino: não lida (passar o mouse no aviso conta como
    // lida), já fora da tela e chegada (ou atualizada) depois da última leitura.
    function isNew(entry) {
        const updated = entry.updated;
        const date = updated instanceof Date && !isNaN(updated.getTime()) ? updated : entry.created;
        return entry.read !== true && entry.expired !== false
            && date instanceof Date && !isNaN(date.getTime())
            && (isNaN(view.lastRead.getTime()) || date.getTime() > view.lastRead.getTime());
    }
    function newText(count) {
        return "· " + (count === 1 ? S.t("1 nova") : S.t("%1 novas").arg(count));
    }

    spacing: style.gapWide

    component IconButton: Rectangle {
        id: button

        property string glyph: ""
        property bool on: false
        property string label: ""
        signal clicked()

        implicitWidth: 28
        implicitHeight: 28
        radius: view.style.radiusSmall
        color: buttonMouse.containsMouse || activeFocus ? view.style.active : "transparent"
        opacity: enabled ? 1 : 0.4
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: button.label
        Keys.onSpacePressed: button.clicked()

        Glyph {
            anchors.centerIn: parent
            width: 16
            height: 16
            name: button.glyph
            color: button.on ? view.style.accent
                 : buttonMouse.containsMouse ? view.style.text : view.style.textSecondary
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
        objectName: "header"
        spacing: view.style.gapTight
        Layout.fillWidth: true

        Glyph {
            name: view.quiet ? "bell-off" : "bell"
            color: view.style.accent
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
            Layout.rightMargin: view.style.gapTight
        }
        Text {
            text: S.t("Notificações")
            color: view.style.text
            font.family: view.style.uiFamily
            font.pointSize: view.style.uiSize
            font.weight: Font.DemiBold
        }
        Text {
            objectName: "newCount"
            visible: view.unreadCount > 0
            text: view.newText(view.unreadCount)
            color: view.style.textMuted
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            Layout.alignment: Qt.AlignBaseline
        }
        Item {
            Layout.fillWidth: true
        }
        IconButton {
            objectName: "quiet"
            glyph: "bell-off"
            on: view.quiet
            label: S.t("Não perturbe")
            Accessible.role: Accessible.CheckBox
            Accessible.checked: view.quiet
            onClicked: view.quietToggled()
        }
        IconButton {
            objectName: "readAll"
            glyph: "checks"
            enabled: view.unreadCount > 0
            label: S.t("Marcar todas como lidas")
            onClicked: view.readAllRequested()
        }
        Text {
            objectName: "clear"
            visible: view.count > 0
            text: S.t("Limpar")
            color: clearMouse.containsMouse ? view.style.text : view.style.textSecondary
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            Layout.leftMargin: view.style.gapTight
            Accessible.role: Accessible.Button
            Accessible.name: text

            MouseArea {
                id: clearMouse
                anchors.fill: parent
                anchors.margins: -4
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.clearRequested()
            }
        }
    }

    Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
    }

    ListView {
        id: list
        objectName: "notifications"
        model: view.notifications
        clip: true
        spacing: view.style.gap
        boundsBehavior: Flickable.StopAtBounds
        reuseItems: true
        visible: count > 0
        Layout.fillWidth: true
        Layout.fillHeight: true

        delegate: Rectangle {
            id: card

            required property int index
            required property var model
            readonly property bool usable: model.hasDefaultAction === true
            readonly property var actionNames: model.actionNames || []
            readonly property var actionLabels: model.actionLabels || []

            function open() {
                if (card.usable) {
                    view.opened(card.index);
                }
            }

            objectName: "notification" + index
            width: ListView.view.width
            implicitHeight: content.implicitHeight + 2 * view.style.gapWide
            radius: view.style.radiusMedium
            color: mouse.containsMouse && card.usable ? view.style.active : view.style.card
            border.color: view.style.borderSubtle

            // Embaixo do resto, que fica por cima e leva os próprios cliques.
            MouseArea {
                id: mouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: card.usable ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: card.open()
            }
            ColumnLayout {
                id: content
                anchors.fill: parent
                anchors.margins: view.style.gapWide
                spacing: view.style.gapTight

                RowLayout {
                    spacing: view.style.gapTight
                    Layout.fillWidth: true

                    Rectangle {
                        objectName: "new"
                        visible: view.isNew(card.model)
                        radius: 3
                        color: view.style.accent
                        Layout.preferredWidth: 6
                        Layout.preferredHeight: 6
                        Layout.rightMargin: 2
                    }
                    // Texto puro: tudo o que vem de uma notificação é de fora.
                    Text {
                        objectName: "app"
                        text: [card.model.applicationName ?? "", view.ago(card.model.created)].filter(function (part) {
                            return part.length > 0;
                        }).join(" · ")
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
                        Accessible.role: Accessible.Button
                        Accessible.name: S.t("Fechar")
                        Layout.preferredWidth: 16
                        Layout.preferredHeight: 16

                        Glyph {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            name: "close"
                            color: closeMouse.containsMouse ? view.style.text : view.style.textMuted
                        }
                        MouseArea {
                            id: closeMouse
                            anchors.fill: parent
                            anchors.margins: -4
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.dismissed(card.index)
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
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Flow {
                    objectName: "actions"
                    visible: card.actionNames.length > 0
                    spacing: view.style.gapTight
                    Layout.fillWidth: true
                    Layout.topMargin: view.style.gapTight

                    Repeater {
                        model: Math.min(3, card.actionNames.length)

                        Rectangle {
                            id: action

                            required property int index
                            readonly property string name: card.actionNames[index]

                            objectName: "action" + index
                            radius: view.style.radiusSmall
                            color: actionMouse.containsMouse ? view.style.active : view.style.input
                            border.color: view.style.borderSubtle
                            implicitWidth: actionLabel.implicitWidth + 2 * view.style.gapWide
                            implicitHeight: 28

                            Text {
                                id: actionLabel
                                anchors.centerIn: parent
                                text: card.actionLabels[action.index] ?? action.name
                                textFormat: Text.PlainText
                                color: view.style.text
                                font.family: view.style.uiFamily
                                font.pointSize: view.style.smallSize
                                font.weight: Font.DemiBold
                            }
                            MouseArea {
                                id: actionMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: view.actionInvoked(card.index, action.name)
                            }
                        }
                    }
                }
            }
        }
    }

    // Sem notificações: o sino e o texto no centro da área livre (âncoras, não o alinhamento do
    // layout, que deixava o bloco encostado à esquerda no popup do Plasma).
    Item {
        objectName: "empty"
        visible: list.count === 0
        Layout.fillWidth: true
        Layout.fillHeight: true

        Column {
            anchors.centerIn: parent
            spacing: view.style.gap

            Glyph {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 32
                height: 32
                name: view.quiet ? "bell-off" : "bell"
                color: view.style.textMuted
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: S.t("Nenhuma notificação")
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
            }
        }
    }
}
