// Símbolo em traço do quadro de 24 x 24 (src/icons/places.toml e src/vitral/glyphs.toml),
// desenhado como uma imagem SVG feita do caminho. Uma Image respeita o recorte das listas
// roladas (um Shape do Qt 6.12 escapava dele) e o cache de imagens reaproveita o mesmo
// símbolo, na mesma cor e tamanho, em todos os itens da pasta.
import QtQuick

Item {
    id: root
    property string path: ""
    property color color: "white"
    property real size: 16
    property real stroke: 1.6 // em px do quadro de 24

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
        cache: true
        smooth: true
    }
}
