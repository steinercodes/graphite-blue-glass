// Moldura das páginas de sistema (ADR 0020, etapa 4): título, os cartões da página e, no fim, os
// módulos do KDE com o resto das opções (abrem no app, com Voltar, ou na janela do KDE).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root
    required property Ui ui
    required property var settings
    property string title: ""
    property string description: ""
    // Ids dos módulos do KDE com o resto das opções ("kcm_pulseaudio").
    property var modules: []
    // Um módulo do KDE aberto dentro da página, depois dos cartões ("plasma/kcms/systemsettings/…").
    property string embedded: ""
    // Falso quando o módulo do Plasma que a página usa não está instalado.
    property bool available: true
    property string unavailableText: i18n.t("Esta página precisa de um módulo do Plasma que não está instalado.")
    default property alias content: body.data
    signal openModule(string id)

    contentWidth: availableWidth
    // A página ocupa o que o layout der: sem isso, a largura dela seguiria a do conteúdo, que segue
    // a dela (um módulo do KDE dentro mexe nas duas, e o Qt avisa do ciclo).
    implicitWidth: 0
    implicitHeight: 0
    clip: true

    ColumnLayout {
        width: root.availableWidth
        spacing: root.ui.geometry.spacing_unit * 5

        PageHeader {
            ui: root.ui
            title: root.title
            description: root.description
            Layout.fillWidth: true
        }
        Card {
            visible: !root.available
            ui: root.ui
            Layout.fillWidth: true
            Text {
                text: root.unavailableText
                color: root.ui.color("color.text.secondary")
                font.family: root.ui.typography.ui_family
                font.pointSize: root.ui.typography.ui_size_pt
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        ColumnLayout {
            id: body
            visible: root.available
            spacing: root.ui.geometry.spacing_unit * 5
            Layout.fillWidth: true
        }
        KcmPanel {
            visible: root.embedded !== ""
            ui: root.ui
            module: root.embedded
            Layout.fillWidth: true
            // O resto da página, com um mínimo: o módulo rola por dentro, e a página só rola numa
            // janela baixa.
            Layout.preferredHeight: Math.max(440, root.availableHeight - y)
        }
        Card {
            id: more
            readonly property var found: root.modules.map(id => root.settings.module(id)).filter(m => m.id !== undefined)
            visible: found.length > 0
            ui: root.ui
            title: i18n.t("Mais opções")
            description: i18n.t("Os módulos do KDE com o resto das configurações.")
            Layout.fillWidth: true

            Repeater {
                model: more.found
                delegate: ModuleRow {
                    required property var modelData
                    ui: root.ui
                    module: modelData
                    Layout.fillWidth: true
                    onClicked: root.openModule(modelData.id)
                }
            }
        }
    }
}
