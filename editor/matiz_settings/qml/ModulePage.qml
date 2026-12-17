// Um módulo do KDE dentro da moldura do Matiz (ADR 0020), com Padrões, Restaurar e Aplicar.
import QtQuick
import QtQuick.Layouts
import org.graphiteblue.settings

ColumnLayout {
    id: root
    required property Ui ui
    required property var module
    property bool canGoBack: false
    signal back()

    spacing: ui.geometry.spacing_unit * 4

    PageHeader {
        ui: root.ui
        title: root.module.name
        description: root.module.description
        // Uma página que o módulo abriu por cima volta para a dele; senão, para a lista.
        canGoBack: root.canGoBack || host.currentIndex > 0
        onBack: host.currentIndex > 0 ? host.back() : root.back()
        Layout.fillWidth: true
    }
    Rectangle {
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: root.ui.geometry.radius_large
        color: root.ui.surface("color.surface.view", "view")
        border.width: root.ui.geometry.border_width
        border.color: root.ui.color("color.border.subtle")
        clip: true

        KcmHost {
            id: host
            anchors.fill: parent
            anchors.margins: root.ui.geometry.border_width
            module: root.module.path
        }
        Text {
            anchors.centerIn: parent
            width: parent.width - 4 * root.ui.geometry.card_padding
            visible: host.failure !== KcmHost.None
            text: host.failure === KcmHost.NotFound ? i18n.t("Módulo não encontrado: %1").arg(host.error)
                : host.error !== "" ? i18n.t("O módulo não abriu: %1").arg(host.error)
                : i18n.t("O módulo não abriu.")
            color: root.ui.color("color.state.negative")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
        }
    }
    RowLayout {
        visible: host.ready && (host.canApply || host.canDefault)
        spacing: root.ui.geometry.spacing_unit * 2
        Layout.fillWidth: true

        TextButton {
            ui: root.ui
            visible: host.canDefault
            enabled: !host.representsDefaults
            glyph: "reset"
            text: i18n.t("Padrões")
            onClicked: host.defaults()
        }
        Item { Layout.fillWidth: true }
        TextButton {
            ui: root.ui
            visible: host.canApply
            enabled: host.needsSave
            text: i18n.t("Restaurar")
            onClicked: host.load()
        }
        TextButton {
            ui: root.ui
            visible: host.canApply
            enabled: host.needsSave
            primary: true
            glyph: host.needsAuthorization ? "lock" : "check"
            text: i18n.t("Aplicar")
            onClicked: host.save()
        }
    }
}
