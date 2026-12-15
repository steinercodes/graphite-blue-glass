pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes

// Anel de progresso: trilho completo e arco do valor a partir do topo, no sentido horário.
Item {
    id: ring

    property real value: 0
    property color color: "white"
    property color track: "gray"
    property real thickness: 3

    readonly property real clamped: Math.max(0, Math.min(1, value))

    implicitWidth: 48
    implicitHeight: 48

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeColor: ring.track
            strokeWidth: ring.thickness
            fillColor: "transparent"
            PathAngleArc {
                centerX: ring.width / 2
                centerY: ring.height / 2
                radiusX: (Math.min(ring.width, ring.height) - ring.thickness) / 2
                radiusY: radiusX
                startAngle: 0
                sweepAngle: 360
            }
        }
        ShapePath {
            strokeColor: ring.clamped > 0 ? ring.color : "transparent"
            strokeWidth: ring.thickness
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc {
                centerX: ring.width / 2
                centerY: ring.height / 2
                radiusX: (Math.min(ring.width, ring.height) - ring.thickness) / 2
                radiusY: radiusX
                startAngle: -90
                sweepAngle: 360 * ring.clamped
            }
        }
    }
}
