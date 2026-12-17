// Um nível (volume, brilho): o botão do símbolo (mudo, quando há), o controle e a porcentagem.
// `value` vai de 0 a `maximum` (1 é 100%); o valor mostrado é sempre o real, mesmo acima do limite.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "quicksettings" as Quick

RowLayout {
    id: root
    required property Ui ui
    property string glyph: ""
    property string label: ""
    property string muteLabel: ""
    property real value: 0
    property real maximum: 1
    property bool canMute: false
    property bool muted: false
    signal moved(real value)
    signal muteToggled()

    spacing: root.ui.geometry.spacing_unit * 3

    AbstractButton {
        id: mute
        implicitWidth: root.ui.geometry.control_height
        implicitHeight: root.ui.geometry.control_height
        enabled: root.canMute
        hoverEnabled: true
        Accessible.name: root.muteLabel
        Accessible.checked: root.muted
        background: Rectangle {
            radius: root.ui.geometry.radius_small
            color: root.muted ? root.ui.alpha("color.state.negative", 0.16)
                 : mute.hovered ? root.ui.alpha("color.surface.active", 0.6) : "transparent"
            border.width: mute.visualFocus ? 2 : 0
            border.color: root.ui.color("color.state.focus")
        }
        contentItem: Item {
            Quick.Glyph {
                anchors.centerIn: parent
                name: root.glyph
                color: root.muted ? root.ui.color("color.state.negative") : root.ui.color("color.text.secondary")
                width: 18
                height: 18
                lineWidth: 1.6
            }
        }
        onClicked: root.muteToggled()
    }
    ThemedSlider {
        id: slider
        ui: root.ui
        from: 0
        to: root.maximum
        stepSize: 0.01
        Layout.fillWidth: true
        Accessible.name: root.label
        // Segue o sistema, menos enquanto é arrastado (o arraste manda o valor a cada passo).
        Binding on value {
            when: !slider.pressed
            value: root.value
        }
        onMoved: root.moved(slider.value)
    }
    Text {
        text: i18n.t("%1%").arg(Math.round(root.value * 100))
        color: root.ui.color("color.text.secondary")
        font.family: root.ui.typography.ui_family
        font.pointSize: root.ui.typography.ui_size_pt
        horizontalAlignment: Text.AlignRight
        Layout.preferredWidth: 44
    }
}
