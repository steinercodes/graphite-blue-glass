// Símbolo em traço do quadro de 24 x 24 (src/icons/places.toml e src/files/glyphs.toml).
import QtQuick
import QtQuick.Shapes

Item {
    id: root
    property string path: ""
    property color color: "white"
    property real size: 16
    property real stroke: 1.6 // em px do quadro de 24

    implicitWidth: size
    implicitHeight: size

    Shape {
        width: 24
        height: 24
        scale: root.size / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        visible: root.path !== ""
        ShapePath {
            strokeColor: root.color
            strokeWidth: root.stroke
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.path }
        }
    }
}
