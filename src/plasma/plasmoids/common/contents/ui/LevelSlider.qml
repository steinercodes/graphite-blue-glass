pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Sound.js" as Sound

// Controle deslizante dos popups da barra (volume, brilho): botão com glifo à esquerda (mudo,
// por exemplo), trilho com a parte cheia na cor de destaque e o valor em porcentagem à direita.
// `value` vai de 0 a `maximum` (1 é 100%; o volume pode passar disso) e vem de fora; arrastar, clicar no trilho, a roda e as setas emitem
// `moved` com o valor novo, sem mudar `value`: quem o tem decide (o Plasma, o PulseAudio).
Item {
    id: slider

    property real value: 0
    // Fim do trilho. Acima de 1, uma marca no trilho mostra onde fica o 100%.
    property real maximum: 1
    property string glyph: ""
    // Apagado: mudo ou indisponível; o trilho fica cinza.
    property bool dimmed: false
    property bool glyphClickable: true
    property string glyphTip: ""
    // Nome para leitores de tela ("Volume", "Brilho").
    property string title: ""
    signal moved(real value)
    signal glyphClicked()

    readonly property Style style: Style {}
    // Durante o arraste, mostra a posição do mouse: o valor de fora chega com atraso.
    property real dragValue: 0
    readonly property real shown: area.pressed ? dragValue : Math.max(0, Math.min(maximum, value))

    implicitWidth: 240
    implicitHeight: 28
    activeFocusOnTab: true

    // Subir com o valor no fim do trilho, ou além dele, não o abaixa (Sound.stepLevel).
    function step(delta) {
        const next = Sound.stepLevel(slider.value, delta, slider.maximum);
        if (next >= 0) {
            slider.moved(next);
        }
    }

    Keys.onLeftPressed: step(-0.05)
    Keys.onRightPressed: step(0.05)
    Keys.onDownPressed: step(-0.05)
    Keys.onUpPressed: step(0.05)
    // M: o mesmo que clicar no glifo (mudo), pelo teclado.
    Keys.onPressed: function (event) {
        if (event.key === Qt.Key_M && event.modifiers === Qt.NoModifier && !event.isAutoRepeat
                && slider.glyphClickable) {
            slider.glyphClicked();
            event.accepted = true;
        }
    }

    Accessible.role: Accessible.Slider
    Accessible.name: slider.title
    Accessible.description: Math.round(Math.max(0, slider.value) * 100) + "%"
    Accessible.onIncreaseAction: slider.step(0.05)
    Accessible.onDecreaseAction: slider.step(-0.05)

    RowLayout {
        anchors.fill: parent
        spacing: slider.style.gap

        Rectangle {
            Layout.preferredWidth: 28
            Layout.preferredHeight: 28
            radius: 14
            color: glyphMouse.containsMouse && slider.glyphClickable ? slider.style.active : "transparent"

            Glyph {
                anchors.centerIn: parent
                width: 16
                height: 16
                name: slider.glyph
                color: slider.dimmed ? slider.style.textMuted : slider.style.textSecondary
            }
            MouseArea {
                id: glyphMouse
                anchors.fill: parent
                enabled: slider.glyphClickable
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: slider.glyphClicked()
            }
        }
        Item {
            id: track
            Layout.fillWidth: true
            Layout.preferredHeight: 28

            Rectangle {
                id: rail
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                height: 6
                radius: 3
                color: slider.style.input
                border.color: slider.style.borderSubtle
                border.width: 1
            }
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.max(height, knob.x + knob.width / 2)
                height: 6
                radius: 3
                color: slider.dimmed ? slider.style.textMuted : slider.style.accent
            }
            Rectangle {
                objectName: "fullMark"
                visible: slider.maximum > 1
                anchors.verticalCenter: parent.verticalCenter
                x: (track.width - knob.width) / slider.maximum + knob.width / 2 - width / 2
                width: 2
                height: 12
                radius: 1
                color: slider.style.borderStrong
            }
            Rectangle {
                id: knob
                anchors.verticalCenter: parent.verticalCenter
                x: slider.shown / slider.maximum * (track.width - width)
                width: 16
                height: 16
                radius: 8
                color: slider.style.text
                border.color: slider.activeFocus ? slider.style.accent : slider.style.borderStrong
                border.width: slider.activeFocus ? 2 : 1
            }
            MouseArea {
                id: area
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                function at(x) {
                    const at = (x - knob.width / 2) / Math.max(1, track.width - knob.width);
                    return Math.max(0, Math.min(1, at)) * slider.maximum;
                }
                onPressed: function (event) {
                    slider.forceActiveFocus();
                    slider.dragValue = at(event.x);
                    slider.moved(slider.dragValue);
                }
                onPositionChanged: function (event) {
                    if (pressed) {
                        slider.dragValue = at(event.x);
                        slider.moved(slider.dragValue);
                    }
                }
                // Passos inteiros de 120, como a roda; touchpads e rodas finas somam frações até um passo.
                property real wheelRest: 0
                onWheel: function (event) {
                    area.wheelRest += event.angleDelta.y;
                    const steps = area.wheelRest > 0 ? Math.floor(area.wheelRest / 120) : Math.ceil(area.wheelRest / 120);
                    if (steps !== 0) {
                        area.wheelRest -= steps * 120;
                        slider.step(steps * 0.05);
                    }
                }
            }
        }
        Text {
            // O valor de verdade, mesmo além do fim do trilho (outro programa pode ter posto 120%).
            objectName: "percent"
            text: Math.round((area.pressed ? slider.dragValue : Math.max(0, slider.value)) * 100) + "%"
            color: slider.dimmed ? slider.style.textMuted : slider.style.textSecondary
            font.family: slider.style.uiFamily
            font.pointSize: slider.style.smallSize
            font.features: { "tnum": 1 }
            horizontalAlignment: Text.AlignRight
            Layout.preferredWidth: 36
        }
    }
}
