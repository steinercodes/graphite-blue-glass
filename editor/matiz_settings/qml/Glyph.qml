// Símbolo em traço do quadro de 24 x 24 (src/settings/glyphs.toml e os do Vitral), desenhado
// como uma imagem SVG feita do caminho, como no Vitral.
import QtQuick

Item {
    id: root
    property string path: ""
    property color color: "white"
    property real size: 16
    property real stroke: 1.6

    implicitWidth: size
    implicitHeight: size

    // "#aarrggbb" não vale em SVG: cor em rgb() e a transparência à parte.
    readonly property string svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="' + path
        + '" fill="none" stroke="rgb(' + Math.round(color.r * 255) + ',' + Math.round(color.g * 255) + ',' + Math.round(color.b * 255)
        + ')" stroke-opacity="' + color.a + '" stroke-width="' + stroke + '" stroke-linecap="round" stroke-linejoin="round"/></svg>'

    Image {
        anchors.fill: parent
        visible: root.path !== ""
        source: root.path === "" ? "" : "data:image/svg+xml;utf8," + encodeURIComponent(root.svg)
        sourceSize: Qt.size(root.size, root.size)
        smooth: true
    }
}
