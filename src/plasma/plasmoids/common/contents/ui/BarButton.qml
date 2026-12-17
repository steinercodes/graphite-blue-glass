pragma ComponentBehavior: Bound

import QtQuick

// Ícone da barra superior: um glifo do tema, com o mesmo destaque dos menus de texto ao passar o
// mouse e com o popup aberto. Com `glyphs` (e um texto opcional, como a carga da bateria), vira
// uma pílula com vários glifos, como o menu do sistema do GNOME.
// A roda do mouse vira passos inteiros (`stepped`), como no ícone de som do macOS e do GNOME.
Item {
    id: button

    property string glyph: ""
    // Vários glifos: [{ name, dimmed }]. Vazio: só `glyph`.
    property var glyphs: []
    property string label: ""
    property bool open: false
    // Um estado que pede atenção (sem som, sem rede): o glifo fica apagado.
    property bool dimmed: false
    signal clicked()
    signal middleClicked()
    signal stepped(int steps)

    readonly property Style style: Style {}
    property real wheelRest: 0

    readonly property var shown: glyphs.length > 0 ? glyphs : [{ name: glyph, dimmed: dimmed }]
    readonly property bool pill: shown.length > 1 || label.length > 0

    implicitWidth: row.implicitWidth + (pill ? 2 * style.gap : 12)
    implicitHeight: 24

    Rectangle {
        anchors.fill: parent
        radius: button.pill ? height / 2 : button.style.radiusSmall
        color: button.open || mouse.containsMouse ? button.style.active : "transparent"
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: button.style.gap

        Repeater {
            model: button.shown
            delegate: Glyph {
                required property var modelData
                width: 16
                height: 16
                name: modelData.name
                color: button.open || mouse.containsMouse ? button.style.text
                    : modelData.dimmed ? button.style.textMuted : button.style.textSecondary
            }
        }
        Text {
            visible: button.label.length > 0
            text: button.label
            anchors.verticalCenter: parent.verticalCenter
            color: button.open || mouse.containsMouse ? button.style.text : button.style.textSecondary
            font.family: button.style.uiFamily
            font.pointSize: button.style.smallSize
            font.features: { "tnum": 1 }
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: function (event) {
            if (event.button === Qt.MiddleButton) {
                button.middleClicked();
            } else {
                button.clicked();
            }
        }
        onWheel: function (event) {
            // Um clique de roda vale 120; touchpads mandam frações, somadas até um passo.
            button.wheelRest += event.angleDelta.y / 120;
            const steps = button.wheelRest > 0 ? Math.floor(button.wheelRest) : Math.ceil(button.wheelRest);
            if (steps !== 0) {
                button.wheelRest -= steps;
                button.stepped(steps);
            }
        }
    }
}
