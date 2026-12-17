pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Calendar.js" as Calendar
import "Strings.js" as S

// Agenda do dia escolhido no calendário: "Agenda · 17 de Dez", os lembretes em ordem de hora
// e "+ Lembrete", que abre a linha de edição (hora e título; Enter grava, Esc desiste). Não grava
// nada: avisa por sinais, e quem a usa guarda na configuração.
ColumnLayout {
    id: view

    property date day: new Date()
    // Lembretes do dia: [{ raw, time, title }], já em ordem.
    property var entries: []
    property var locale: Qt.locale()
    property bool editing: false
    // A hora digitada não serviu: o campo fica vermelho até mudar.
    property bool timeInvalid: false
    signal added(string time, string title)
    signal removed(string raw)

    readonly property Style style: Style {}

    function startEditing() {
        view.timeInvalid = false;
        timeField.text = "";
        titleField.text = "";
        view.editing = true;
        timeField.forceActiveFocus();
    }
    function finishEditing() {
        view.editing = false;
        view.timeInvalid = false;
    }
    function submit() {
        if (titleField.text.trim().length === 0) {
            titleField.forceActiveFocus();
            return;
        }
        view.added(timeField.text, titleField.text);
    }

    spacing: style.gap

    component Field: Rectangle {
        id: field

        property alias text: textInput.text
        property alias input: textInput
        property string placeholder: ""
        property bool mono: false
        property bool invalid: false

        implicitHeight: 28
        radius: view.style.radiusSmall
        color: view.style.input
        border.width: 1
        border.color: field.invalid ? view.style.red
                    : textInput.activeFocus ? view.style.accent : view.style.borderSubtle

        TextInput {
            id: textInput
            anchors.fill: parent
            anchors.leftMargin: view.style.gap
            anchors.rightMargin: view.style.gap
            verticalAlignment: TextInput.AlignVCenter
            clip: true
            color: view.style.text
            selectionColor: view.style.accent
            selectedTextColor: view.style.textOnAccent
            font.family: field.mono ? view.style.monoFamily : view.style.uiFamily
            font.pointSize: view.style.uiSize
            Keys.onReturnPressed: view.submit()
            Keys.onEnterPressed: view.submit()
            Keys.onEscapePressed: view.finishEditing()

            Text {
                anchors.fill: parent
                verticalAlignment: Text.AlignVCenter
                visible: textInput.text.length === 0
                text: field.placeholder
                color: view.style.textMuted
                font: textInput.font
            }
        }
    }

    RowLayout {
        spacing: view.style.gapTight
        Layout.fillWidth: true

        Text {
            objectName: "title"
            text: S.t("Agenda · %1").arg(Calendar.titleCase(view.day.toLocaleDateString(view.locale,
                                                                                          S.t("d 'de' MMM"))))
            color: view.style.text
            font.family: view.style.uiFamily
            font.pointSize: view.style.uiSize
            font.weight: Font.DemiBold
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Text {
            objectName: "add"
            text: S.t("+ Lembrete")
            color: addMouse.containsMouse ? view.style.text : view.style.textSecondary
            font.family: view.style.uiFamily
            font.pointSize: view.style.smallSize
            Accessible.role: Accessible.Button
            Accessible.name: S.t("Novo lembrete")

            MouseArea {
                id: addMouse
                anchors.fill: parent
                anchors.margins: -4
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: view.editing ? view.finishEditing() : view.startEditing()
            }
        }
    }

    Repeater {
        model: view.entries

        Rectangle {
            id: row

            required property int index
            required property var modelData

            objectName: "entry" + index
            radius: view.style.radiusSmall
            color: view.style.card
            border.color: view.style.borderSubtle
            implicitHeight: 34
            Layout.fillWidth: true

            HoverHandler {
                id: rowHover
            }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: view.style.gap
                anchors.rightMargin: view.style.gapTight
                spacing: view.style.gap

                Text {
                    objectName: "time"
                    text: row.modelData.time
                    color: view.style.textMuted
                    font.family: view.style.monoFamily
                    font.pointSize: view.style.smallSize
                }
                // Texto puro: o título foi digitado, e o Text do QML interpretaria HTML.
                Text {
                    objectName: "label"
                    text: row.modelData.title
                    textFormat: Text.PlainText
                    color: view.style.text
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.uiSize
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Item {
                    objectName: "remove"
                    opacity: rowHover.hovered ? 1 : 0
                    Accessible.role: Accessible.Button
                    Accessible.name: S.t("Remover lembrete")
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22

                    Glyph {
                        anchors.centerIn: parent
                        width: 12
                        height: 12
                        name: "close"
                        color: removeMouse.containsMouse ? view.style.text : view.style.textSecondary
                    }
                    MouseArea {
                        id: removeMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: view.removed(row.modelData.raw)
                    }
                }
            }
        }
    }

    RowLayout {
        objectName: "editor"
        visible: view.editing
        spacing: view.style.gapTight
        Layout.fillWidth: true

        Field {
            id: timeField
            objectName: "timeField"
            placeholder: "09:00"
            mono: true
            invalid: view.timeInvalid
            Layout.preferredWidth: 68
            Connections {
                target: timeField.input
                function onTextChanged() {
                    view.timeInvalid = false;
                }
            }
        }
        Field {
            id: titleField
            objectName: "titleField"
            placeholder: S.t("Novo lembrete")
            Layout.fillWidth: true
        }
    }

    Text {
        objectName: "empty"
        visible: view.entries.length === 0 && !view.editing
        text: S.t("Nenhum lembrete neste dia")
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
    }
}
