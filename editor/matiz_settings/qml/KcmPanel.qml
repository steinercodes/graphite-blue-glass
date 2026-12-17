// Um módulo do KDE num quadro do tema, com Padrões, Restaurar e Aplicar quando o módulo os tem
// (ADR 0020). Usado pela página de um módulo e pelas páginas do Matiz que trazem um módulo dentro.
import QtQuick
import QtQuick.Layouts
import org.graphiteblue.settings

ColumnLayout {
    id: root
    required property Ui ui
    // Caminho do plugin ("plasma/kcms/systemsettings/kcm_wallpaper").
    required property string module
    property bool showButtons: true
    readonly property alias host: host

    spacing: ui.geometry.spacing_unit * 4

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
            module: root.module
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
        visible: root.showButtons && host.ready && (host.canApply || host.canDefault)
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
