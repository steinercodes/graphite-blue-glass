// Papel de parede (ADR 0020, etapa 3): o do tema, que o instalador aplica e desfaz com o plano
// antes, e o módulo de papel de parede do KDE, para escolher outra imagem.
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property Ui ui
    required property var editor
    required property var settings

    readonly property var item: root.editor.items.find(entry => entry.key === "wallpaper") || null
    readonly property string image: root.settings.themeWallpaper(root.editor.theme, root.editor.themeName)
    readonly property string mode: root.editor.installedMode !== "" ? root.editor.installedMode : "glass"

    spacing: ui.geometry.spacing_unit * 4
    Component.onCompleted: root.editor.refreshStatus()

    PageHeader {
        ui: root.ui
        title: i18n.t("Papel de parede")
        description: i18n.t("O papel de parede do tema ou qualquer outra imagem, em todas as telas.")
        Layout.fillWidth: true
    }
    Card {
        ui: root.ui
        Layout.fillWidth: true

        RowLayout {
            spacing: root.ui.geometry.card_padding
            Layout.fillWidth: true

            Rectangle {
                Layout.preferredWidth: 236
                Layout.preferredHeight: 100
                radius: root.ui.geometry.radius_medium
                color: root.ui.color("color.surface.input")
                border.width: root.ui.geometry.border_width
                border.color: root.ui.color("color.border.subtle")
                clip: true
                Image {
                    anchors.fill: parent
                    anchors.margins: 1
                    visible: root.image !== ""
                    source: root.image
                    sourceSize: Qt.size(472, 200)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                }
            }
            ColumnLayout {
                spacing: 4
                Layout.fillWidth: true
                Text {
                    text: i18n.t("Papel de parede do %1").arg(root.editor.themeName)
                    color: root.ui.color("color.text.primary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt + 1
                    font.weight: Font.DemiBold
                }
                Text {
                    text: root.item === null || !root.item.known ? i18n.t("Estado ainda não lido.")
                        : root.item.applied ? i18n.t("Em uso no desktop.")
                        : i18n.t("O desktop usa outro papel de parede.")
                    color: root.ui.color("color.text.secondary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.ui_size_pt
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
                RowLayout {
                    spacing: root.ui.geometry.spacing_unit * 2
                    Layout.topMargin: 6
                    TextButton {
                        ui: root.ui
                        primary: root.item !== null && !root.item.applied
                        glyph: "wallpaper"
                        text: root.item !== null ? root.item.applyLabel : i18n.t("Aplicar")
                        enabled: root.item !== null && root.item.canApply && !root.editor.busy
                        onClicked: root.editor.prepare("wallpaper", "apply", root.mode)
                    }
                    TextButton {
                        ui: root.ui
                        visible: root.item !== null && root.item.canRevert
                        text: i18n.t("Voltar ao anterior")
                        enabled: !root.editor.busy
                        onClicked: root.editor.prepare("wallpaper", "revert", root.mode)
                    }
                }
            }
        }
    }
    KcmPanel {
        ui: root.ui
        module: "plasma/kcms/systemsettings/kcm_wallpaper"
        Layout.fillWidth: true
        Layout.fillHeight: true
    }
}
