// Diálogo modal com as cores do tema: título, conteúdo e botões Cancelar e confirmar.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: dialog
    required property var ui
    property string title: ""
    property string acceptText: i18n.t("OK")
    property bool destructive: false
    property bool acceptEnabled: true
    default property alias content: body.data

    signal accepted

    function accept() {
        close();
        accepted();
    }

    modal: true
    focus: true
    padding: 20
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    Overlay.modal: Rectangle {
        color: Qt.rgba(0, 0, 0, 0.35)
    }
    background: Rectangle {
        radius: dialog.ui.geometry.radius_large
        color: dialog.ui.color("color.surface.card_raised")
        border.width: dialog.ui.geometry.border_width
        border.color: dialog.ui.color("color.border.strong")
    }

    contentItem: ColumnLayout {
        spacing: 16
        Text {
            text: dialog.title
            color: dialog.ui.color("color.text.primary")
            font.family: dialog.ui.typography.ui_family
            font.pointSize: dialog.ui.typography.ui_size_pt + 1
            font.weight: Font.DemiBold
        }
        Item {
            id: body
            Layout.fillWidth: true
            implicitWidth: childrenRect.width
            implicitHeight: childrenRect.height
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            spacing: 8
            ActionButton {
                ui: dialog.ui
                text: i18n.t("Cancelar")
                onClicked: dialog.close()
            }
            ActionButton {
                ui: dialog.ui
                text: dialog.acceptText
                role: dialog.destructive ? "destructive" : "accent"
                enabled: dialog.acceptEnabled
                onClicked: dialog.accept()
            }
        }
    }
}
