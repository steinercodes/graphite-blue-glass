// Janela de confirmação no tema: título, texto, conteúdo opcional e os botões.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: root
    required property Ui ui
    property string title: ""
    property string text: ""
    property string acceptText: i18n.t("Confirmar")
    property bool acceptEnabled: true
    // Sem o Cancelar: diálogos que só mostram ou escolhem algo, sem nada a confirmar.
    property bool showCancel: true
    default property alias content: extra.data
    signal accepted()
    signal rejected()

    function accept() {
        close();
        accepted();
    }

    anchors.centerIn: Overlay.overlay
    width: Math.min(640, parent ? parent.width - 80 : 640)
    modal: true
    focus: true
    padding: ui.geometry.card_padding + 4
    closePolicy: Popup.CloseOnEscape
    onClosed: if (!acceptedNow) rejected()
    onOpened: acceptedNow = false
    property bool acceptedNow: false

    Overlay.modal: Rectangle {
        color: Qt.rgba(0, 0, 0, 0.45)
    }
    background: Rectangle {
        radius: root.ui.geometry.radius_window
        color: root.ui.color("color.surface.window")
        border.width: root.ui.geometry.border_width
        border.color: root.ui.color("color.border.strong")
    }
    contentItem: ColumnLayout {
        spacing: root.ui.geometry.spacing_unit * 4
        Text {
            text: root.title
            color: root.ui.color("color.text.primary")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt + 3
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        Text {
            visible: text !== ""
            text: root.text
            color: root.ui.color("color.text.secondary")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        ColumnLayout {
            id: extra
            Layout.fillWidth: true
        }
        RowLayout {
            spacing: root.ui.geometry.spacing_unit * 2
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            TextButton {
                ui: root.ui
                visible: root.showCancel
                text: i18n.t("Cancelar")
                onClicked: root.close()
            }
            TextButton {
                ui: root.ui
                primary: true
                enabled: root.acceptEnabled
                text: root.acceptText
                onClicked: {
                    root.acceptedNow = true;
                    root.accept();
                }
            }
        }
    }
}
