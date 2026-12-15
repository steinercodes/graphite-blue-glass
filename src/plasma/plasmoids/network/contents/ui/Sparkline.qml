pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes

// Gráfico de linha simples: `values` (não negativos) da esquerda para a direita, normalizados pelo maior.
Item {
    id: spark

    property var values: []
    property color color: "white"
    property real lineWidth: 1.6

    readonly property real peak: Math.max.apply(null, values.concat([1]))
    readonly property var points: values.map(function (value, index) {
        var x = values.length > 1 ? index * width / (values.length - 1) : 0;
        var y = height - lineWidth - (height - 2 * lineWidth) * value / peak;
        return Qt.point(x, y);
    })

    implicitHeight: 40

    Shape {
        anchors.fill: parent
        visible: spark.values.length > 1
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeColor: spark.color
            strokeWidth: spark.lineWidth
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathPolyline { path: spark.points }
        }
    }
}
