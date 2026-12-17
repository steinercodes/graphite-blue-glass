// Aplicar no desktop: a página Aplicar do editor (cada parte do tema, com o plano do instalador
// antes de cada ação) dentro da moldura das Configurações.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../matiz_editor/qml" as EditorUi

ColumnLayout {
    id: root
    required property Ui ui
    required property var editor

    spacing: ui.geometry.spacing_unit * 4

    PageHeader {
        ui: root.ui
        title: i18n.t("Aplicar no desktop")
        description: i18n.t("Cada parte do tema, com o estado atual. Toda ação mostra antes o plano do instalador, que faz backup do que troca.")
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

        ScrollView {
            id: scroll
            anchors.fill: parent
            anchors.margins: root.ui.geometry.card_padding
            contentWidth: availableWidth
            EditorUi.ApplyPage {
                width: scroll.availableWidth
                editor: root.editor
            }
        }
    }
}
