// Grupos de módulos (uma categoria do KDE ou o resultado da busca) em cartões.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root
    required property Ui ui
    // [{ id, name, modules: [...] }]
    property var groups: []
    property string emptyText: ""
    signal chosen(var module)

    contentWidth: availableWidth
    // A largura vem do layout (fillWidth), não do conteúdo: evita o ciclo de largura com ele.
    implicitWidth: 0
    clip: true

    ColumnLayout {
        width: root.availableWidth
        spacing: root.ui.geometry.spacing_unit * 4

        Text {
            visible: root.groups.length === 0 && root.emptyText !== ""
            text: root.emptyText
            color: root.ui.color("color.text.muted")
            font.family: root.ui.typography.ui_family
            font.pointSize: root.ui.typography.ui_size_pt
            Layout.topMargin: root.ui.geometry.spacing_unit * 4
        }
        Repeater {
            model: root.groups
            delegate: ColumnLayout {
                id: group
                required property var modelData
                spacing: root.ui.geometry.spacing_unit * 2
                Layout.fillWidth: true

                Text {
                    visible: group.modelData.name !== ""
                    text: group.modelData.name
                    color: root.ui.color("color.text.secondary")
                    font.family: root.ui.typography.ui_family
                    font.pointSize: root.ui.typography.small_size_pt + 1
                    font.weight: root.ui.typography.title_weight
                    font.capitalization: Font.AllUppercase
                    font.letterSpacing: 0.6
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: rows.implicitHeight + 2 * root.ui.geometry.spacing_unit * 2
                    radius: root.ui.geometry.radius_large
                    color: root.ui.surface("color.surface.card", "view")
                    border.width: root.ui.geometry.border_width
                    border.color: root.ui.color("color.border.subtle")

                    ColumnLayout {
                        id: rows
                        anchors.fill: parent
                        anchors.margins: root.ui.geometry.spacing_unit * 2
                        spacing: 0
                        Repeater {
                            model: group.modelData.modules
                            delegate: ModuleRow {
                                required property var modelData
                                ui: root.ui
                                module: modelData
                                Layout.fillWidth: true
                                onClicked: root.chosen(modelData)
                            }
                        }
                    }
                }
            }
        }
        Item { Layout.preferredHeight: root.ui.geometry.spacing_unit * 2 }
    }
}
