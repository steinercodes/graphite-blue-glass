// Atalhos (ADR 0020, etapa 3): os que o Matiz configura e, abaixo, o módulo de atalhos do KDE,
// onde todos eles (os do Matiz também) se mudam.
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property Ui ui

    spacing: ui.geometry.spacing_unit * 4

    PageHeader {
        ui: root.ui
        title: i18n.t("Atalhos")
        description: i18n.t("Os atalhos do Matiz e todos os do sistema. Para mudar um, procure-o na lista do KDE abaixo.")
        Layout.fillWidth: true
    }
    Card {
        ui: root.ui
        title: i18n.t("Do Matiz")
        Layout.fillWidth: true

        Flow {
            spacing: root.ui.geometry.spacing_unit * 6
            Layout.fillWidth: true
            Repeater {
                // O que o layout e o `vitral apply` gravam (docs/installation.md); o Meta+V é do Klipper.
                model: [
                    { keys: ["Meta"], text: i18n.t("Abrir o lançador de aplicativos") },
                    { keys: ["Alt", "F1"], text: i18n.t("Abrir o lançador de aplicativos") },
                    { keys: ["Meta", "E"], text: i18n.t("Abrir o Vitral (com o Vitral como padrão)") },
                    { keys: ["Meta", "V"], text: i18n.t("Histórico da área de transferência") }
                ]
                delegate: RowLayout {
                    id: shortcut
                    required property var modelData
                    spacing: root.ui.geometry.spacing_unit * 2
                    Repeater {
                        model: shortcut.modelData.keys
                        delegate: Rectangle {
                            required property string modelData
                            implicitWidth: keyText.implicitWidth + 14
                            implicitHeight: 24
                            radius: root.ui.geometry.radius_small
                            color: root.ui.color("color.surface.card_raised")
                            border.width: root.ui.geometry.border_width
                            border.color: root.ui.color("color.border.strong")
                            Text {
                                id: keyText
                                anchors.centerIn: parent
                                text: parent.modelData
                                color: root.ui.color("color.text.primary")
                                font.family: root.ui.typography.mono_family
                                font.pointSize: root.ui.typography.ui_size_pt - 1
                            }
                        }
                    }
                    Text {
                        text: shortcut.modelData.text
                        color: root.ui.color("color.text.secondary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                    }
                }
            }
        }
    }
    KcmPanel {
        ui: root.ui
        module: "plasma/kcms/systemsettings/kcm_keys"
        Layout.fillWidth: true
        Layout.fillHeight: true
    }
}
