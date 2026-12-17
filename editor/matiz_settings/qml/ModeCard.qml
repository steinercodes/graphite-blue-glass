// Cartão de um modo visual (Solid ou Glass), com uma miniatura da área de trabalho no modo.
// `colors` e `opacity` vêm da edição atual (editor.preview), então a miniatura mostra o destaque
// e o nível do Glass escolhidos antes de aplicar.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: root
    required property Ui ui
    required property string mode
    required property var preview
    property string title: ""
    property string description: ""
    property bool selected: false

    readonly property var colors: preview.colors || ({})
    readonly property var levels: preview.opacity ? preview.opacity[mode] : ({})
    function tone(name, amount) {
        const c = Qt.color(root.colors[name] || "#000000");
        return Qt.rgba(c.r, c.g, c.b, amount === undefined ? 1 : amount);
    }

    padding: ui.geometry.card_padding
    implicitHeight: column.implicitHeight + topPadding + bottomPadding
    hoverEnabled: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: title
    Accessible.checked: selected

    background: Rectangle {
        radius: root.ui.geometry.radius_large
        color: root.hovered ? root.ui.color("color.surface.card_raised") : root.ui.surface("color.surface.card", "view")
        border.width: root.selected || root.visualFocus ? 2 : root.ui.geometry.border_width
        border.color: root.visualFocus ? root.ui.color("color.state.focus")
                    : root.selected ? root.ui.color("color.accent.base") : root.ui.color("color.border.subtle")
    }
    contentItem: Item {
        ColumnLayout {
            id: column
            width: parent.width
            spacing: root.ui.geometry.spacing_unit * 3

            // Miniatura: um fundo colorido (onde a translucidez aparece), a barra e uma janela.
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 128
                radius: root.ui.geometry.radius_medium
                clip: true
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: root.tone("color_accent_base") }
                    GradientStop { position: 0.55; color: root.tone("color_accent_secondary") }
                    GradientStop { position: 1; color: root.tone("color_surface_window") }
                }
                // Manchas claras no fundo: é sobre elas que a translucidez do Glass aparece.
                Repeater {
                    model: [[0.3, 0.55, "color_tint_cyan"], [0.62, 0.35, "color_tint_pink"], [0.48, 0.85, "color_tint_yellow"]]
                    delegate: Rectangle {
                        required property var modelData
                        x: parent.width * modelData[0] - 30
                        y: parent.height * modelData[1] - 30
                        width: 60
                        height: 60
                        radius: 30
                        color: root.tone(modelData[2])
                    }
                }
                Rectangle {
                    width: parent.width
                    height: 14
                    color: root.tone("color_surface_window_alt", root.levels.panel)
                }
                Rectangle {
                    x: parent.width * 0.14
                    y: 26
                    width: parent.width * 0.72
                    height: parent.height - 38
                    radius: 6
                    color: root.tone("color_surface_window", root.levels.popup)
                    border.width: 1
                    border.color: root.tone("color_border_strong")
                    Rectangle {
                        width: parent.width
                        height: 16
                        radius: 6
                        color: root.tone("color_surface_header", root.levels.header)
                    }
                    Column {
                        x: 12
                        y: 26
                        spacing: 6
                        Repeater {
                            model: [0.7, 0.5, 0.6]
                            delegate: Rectangle {
                                required property var modelData
                                required property int index
                                width: (root.width * 0.72 - 24) * modelData
                                height: 6
                                radius: 3
                                color: index === 0 ? root.tone("color_accent_base") : root.tone("color_text_secondary", 0.6)
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    spacing: 2
                    Layout.fillWidth: true
                    Text {
                        text: root.title
                        color: root.ui.color("color.text.primary")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt + 1
                        font.weight: Font.DemiBold
                    }
                    Text {
                        text: root.description
                        color: root.ui.color("color.text.muted")
                        font.family: root.ui.typography.ui_family
                        font.pointSize: root.ui.typography.ui_size_pt
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
                Rectangle {
                    visible: root.selected
                    Layout.preferredWidth: 24
                    Layout.preferredHeight: 24
                    Layout.alignment: Qt.AlignTop
                    radius: 12
                    color: root.ui.color("color.accent.base")
                    Glyph {
                        anchors.centerIn: parent
                        path: root.ui.glyph("check")
                        color: root.ui.color("color.text.on_accent")
                        size: 14
                        stroke: 2.2
                    }
                }
            }
        }
    }
}
