// Sobre: o tema do Matiz e o sistema (o módulo "Sobre este sistema" do KDE, dentro da moldura).
import QtQuick
import QtQuick.Layouts
import org.graphiteblue.settings

ColumnLayout {
    id: root
    required property Ui ui
    required property var settings

    spacing: ui.geometry.spacing_unit * 4

    PageHeader {
        ui: root.ui
        title: i18n.t("Sobre")
        description: i18n.t("O tema do Matiz e as informações deste sistema.")
        Layout.fillWidth: true
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: info.implicitHeight + 2 * root.ui.geometry.card_padding
        radius: root.ui.geometry.radius_large
        color: root.ui.surface("color.surface.card", "view")
        border.width: root.ui.geometry.border_width
        border.color: root.ui.color("color.border.subtle")

        RowLayout {
            id: info
            anchors.fill: parent
            anchors.margins: root.ui.geometry.card_padding
            spacing: root.ui.geometry.card_padding
            Rectangle {
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                radius: root.ui.geometry.radius_medium
                color: root.ui.color("color.surface.card_raised")
                border.width: root.ui.geometry.border_width
                border.color: root.ui.color("color.border.strong")
                Glyph {
                    anchors.centerIn: parent
                    path: root.ui.glyph("appearance")
                    color: root.ui.color("color.accent.base")
                    size: 22
                }
            }
            ColumnLayout {
                spacing: 2
                Layout.fillWidth: true
                Text {
                    text: "Matiz"
                    color: root.ui.color("color.text.primary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt + 2
                    font.weight: Font.DemiBold
                }
                Text {
                    text: (root.ui.glass ? i18n.t("Modo Glass") : i18n.t("Modo Solid"))
                          + " · Qt " + root.settings.about.qt + " · Linux " + root.settings.about.kernel
                    color: root.ui.color("color.text.muted")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }
        }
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
            anchors.fill: parent
            anchors.margins: root.ui.geometry.border_width
            module: "plasma/kcms/kcm_about-distro"
        }
    }
}
