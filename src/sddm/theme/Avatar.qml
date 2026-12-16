// Foto do usuário num círculo, com um anel violeta que acende quando o campo de senha
// tem o foco. Sem foto (ou sem aceleração gráfica para recortar o círculo), as iniciais.
// A foto genérica do SDDM (FacesDir/.face.icon, dada a quem não escolheu uma) conta como
// sem foto: as iniciais nas cores do tema ficam melhores que um boneco cinza.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Effects

Item {
    id: root

    required property Style style
    required property string fontFamily
    property string source
    property string label
    property bool active: false

    readonly property bool hardware: GraphicsInfo.api !== GraphicsInfo.Software
    readonly property bool genericFace: /\/faces\/\.face\.icon$/.test(source)
    readonly property bool hasPhoto: source !== "" && !genericFace && photo.status === Image.Ready && hardware

    function initials(text: string): string {
        const words = text.trim().split(/\s+/).filter(word => word.length > 0)
        if (words.length === 0)
            return "?"
        const first = words[0][0]
        const last = words.length > 1 ? words[words.length - 1][0] : ""
        return String(first + last).toUpperCase()
    }

    implicitWidth: 104
    implicitHeight: 104

    Rectangle {
        anchors.fill: parent
        anchors.margins: -5
        radius: width / 2
        color: "transparent"
        border.width: 2
        border.color: root.style.focus
        opacity: root.active ? 0.9 : 0

        Behavior on opacity {
            NumberAnimation { duration: 250 }
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        visible: !root.hasPhoto
        gradient: Gradient {
            GradientStop { position: 0.0; color: root.style.active }
            GradientStop { position: 1.0; color: Qt.tint(root.style.active, Qt.rgba(root.style.glow.r, root.style.glow.g, root.style.glow.b, 0.45)) }
        }
        border.width: 1
        border.color: root.style.borderStrong

        Text {
            anchors.centerIn: parent
            text: root.initials(root.label)
            color: root.style.text
            font.family: root.fontFamily
            font.pixelSize: Math.round(root.height * 0.36)
            font.weight: Font.Light
            textFormat: Text.PlainText
        }
    }

    Image {
        id: photo

        objectName: "photo"
        anchors.fill: parent
        source: root.source === "" || root.genericFace ? "" : (root.source.startsWith("/") ? "file://" + root.source : root.source)
        // Síncrona: a foto (pequena) já está no primeiro quadro, sem as iniciais piscando antes.
        asynchronous: false
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(width * 2, height * 2)
        visible: false
    }

    MultiEffect {
        anchors.fill: parent
        visible: root.hasPhoto
        source: photo
        maskEnabled: true
        maskSource: circle
    }

    Rectangle {
        id: circle

        anchors.fill: parent
        radius: width / 2
        visible: false
        layer.enabled: true
    }
}
