// Ícones de traço da tela de login, desenhados numa grade de 24 px e escalados.
// Vetoriais e coloridos pelo estilo: sem arquivos de imagem nem tema de ícones,
// que o usuário do SDDM não teria.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes

Item {
    id: root

    property string name
    property color color: "white"
    property real strokeWidth: 1.75

    readonly property var paths: ({
        "power": "M12 3.5 V11.5 M7 6.6 A7.5 7.5 0 1 0 17 6.6",
        "restart": "M19.5 12 A7.5 7.5 0 1 1 16.8 6.2 M17.5 3 V6.6 H13.9",
        "suspend": "M19.5 14.2 A7.8 7.8 0 1 1 9.8 4.5 A6.2 6.2 0 0 0 19.5 14.2 Z",
        "hibernate": "M12 3.5 V20.5 M4.6 7.75 L19.4 16.25 M4.6 16.25 L19.4 7.75 M9.6 4.9 L12 7 L14.4 4.9 M9.6 19.1 L12 17 L14.4 19.1",
        "arrow": "M5 12 H19 M13.5 6.5 L19 12 L13.5 17.5",
        "chevron": "M7.5 10 L12 14.5 L16.5 10",
        "check": "M5.5 12.5 L10 17 L18.5 7.5",
        "capslock": "M12 4.5 L18.5 11 H15 V15 H9 V11 H5.5 Z M9 18.5 H15",
        "user": "M12 12 A4 4 0 1 0 12 4 A4 4 0 1 0 12 12 Z M4.5 20 A7.5 7.5 0 0 1 19.5 20",
        "keyboard": "M3.5 7 H20.5 V17 H3.5 Z M7 10.5 H7.01 M10.5 10.5 H10.51 M14 10.5 H14.01 M17.5 10.5 H17.51 M8 14 H16"
    })

    implicitWidth: 24
    implicitHeight: 24

    Shape {
        width: 24
        height: 24
        scale: Math.min(root.width, root.height) / 24
        transformOrigin: Item.TopLeft
        x: (root.width - Math.min(root.width, root.height)) / 2
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeColor: root.color
            strokeWidth: root.strokeWidth
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin

            PathSvg {
                path: root.paths[root.name] ?? ""
            }
        }
    }
}
