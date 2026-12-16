pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes

// Ícones de traço do Matiz (24x24), os mesmos da prévia (src/preview/desktop.svg.in).
// `name` escolhe o ícone; `color` pinta traço e preenchimento. Sem dependência do tema de ícones.
Item {
    id: glyph

    property string name: ""
    property color color: "white"
    property real lineWidth: 1.7
    implicitWidth: 16
    implicitHeight: 16

    readonly property var strokes: ({
        "arrow-down": "M12 5 V19 M6 13 L12 19 L18 13",
        "arrow-up": "M12 19 V5 M6 11 L12 5 L18 11",
        "arrow-right": "M5 12 H19 M13 6 L19 12 L13 18",
        "bag": "M5 8 H19 L18 21 H6 Z M9 8 V6.5 A3 3 0 0 1 15 6.5 V8",
        "battery": "M4.2 7 H16.8 A2.2 2.2 0 0 1 19 9.2 V14.8 A2.2 2.2 0 0 1 16.8 17 H4.2 A2.2 2.2 0 0 1 2 14.8 V9.2 A2.2 2.2 0 0 1 4.2 7 Z M21 10.5 V13.5",
        "bell": "M6 16 V11 A6 6 0 0 1 18 11 V16 L19.5 18 H4.5 Z M10 21 H14",
        "calendar": "M5 5 H19 A2 2 0 0 1 21 7 V19 A2 2 0 0 1 19 21 H5 A2 2 0 0 1 3 19 V7 A2 2 0 0 1 5 5 Z M3 10 H21 M8 3 V7 M16 3 V7",
        "chev-down": "M7 10 L12 15 L17 10",
        "chev-left": "M15 6 L9 12 L15 18",
        "chev-right": "M9 6 L15 12 L9 18",
        "cloud": "M7.5 18 H17 A4 4 0 0 0 17.6 10.05 A5.5 5.5 0 0 0 7.1 9.1 A4.5 4.5 0 0 0 7.5 18 Z",
        "cloud-sun": "M7.94 11.65 A3.2 3.2 0 1 1 11.65 7.94 M4.96 12.04 L3.83 13.17 M3.5 8.5 L1.9 8.5 M4.96 4.96 L3.83 3.83 M8.5 3.5 L8.5 1.9 M12.04 4.96 L13.17 3.83 M11.05 19.49 H18.46 A3.12 3.12 0 0 0 18.93 13.29 A4.29 4.29 0 0 0 10.74 12.55 A3.51 3.51 0 0 0 11.05 19.49 Z",
        "code": "M8.5 7.5 L4 12 L8.5 16.5 M15.5 7.5 L20 12 L15.5 16.5 M13.5 5.5 L10.5 18.5",
        "desktop": "M5 4 H19 A2 2 0 0 1 21 6 V14 A2 2 0 0 1 19 16 H5 A2 2 0 0 1 3 14 V6 A2 2 0 0 1 5 4 Z M8 20 H16 M12 16 V20",
        "download": "M12 4 V15 M7 10 L12 15 L17 10 M5 20 H19",
        "drive": "M5 13 H19 A2 2 0 0 1 21 15 V18 A2 2 0 0 1 19 20 H5 A2 2 0 0 1 3 18 V15 A2 2 0 0 1 5 13 Z M5 13 L7.5 5 H16.5 L19 13",
        "file": "M6 3 H14 L19 8 V21 H6 Z M14 3 V8 H19 M9 13 H16 M9 17 H14",
        "fog": "M4 8 H20 M6 12 H18 M4 16 H20 M8 20 H16",
        "folder": "M3 7.5 A1.5 1.5 0 0 1 4.5 6 H9 L11 8 H19.5 A1.5 1.5 0 0 1 21 9.5 V17.5 A1.5 1.5 0 0 1 19.5 19 H4.5 A1.5 1.5 0 0 1 3 17.5 Z",
        "folder-plus": "M3 7.5 A1.5 1.5 0 0 1 4.5 6 H9 L11 8 H19.5 A1.5 1.5 0 0 1 21 9.5 V17.5 A1.5 1.5 0 0 1 19.5 19 H4.5 A1.5 1.5 0 0 1 3 17.5 Z M12 10.5 V16.5 M9 13.5 H15",
        "gear": "M6 12 A6 6 0 1 0 18 12 A6 6 0 1 0 6 12 Z M9.7 12 A2.3 2.3 0 1 0 14.3 12 A2.3 2.3 0 1 0 9.7 12 Z M12 2.5 V5.5 M12 18.5 V21.5 M2.5 12 H5.5 M18.5 12 H21.5 M5.3 5.3 L7.4 7.4 M16.6 16.6 L18.7 18.7 M5.3 18.7 L7.4 16.6 M16.6 7.4 L18.7 5.3",
        "globe": "M3 12 A9 9 0 1 0 21 12 A9 9 0 1 0 3 12 Z M8 12 A4 9 0 1 0 16 12 A4 9 0 1 0 8 12 Z M3 12 H21",
        "grid": "M5.6 4 H8.9 A1.6 1.6 0 0 1 10.5 5.6 V8.9 A1.6 1.6 0 0 1 8.9 10.5 H5.6 A1.6 1.6 0 0 1 4 8.9 V5.6 A1.6 1.6 0 0 1 5.6 4 Z M15.1 4 H18.4 A1.6 1.6 0 0 1 20 5.6 V8.9 A1.6 1.6 0 0 1 18.4 10.5 H15.1 A1.6 1.6 0 0 1 13.5 8.9 V5.6 A1.6 1.6 0 0 1 15.1 4 Z M5.6 13.5 H8.9 A1.6 1.6 0 0 1 10.5 15.1 V18.4 A1.6 1.6 0 0 1 8.9 20 H5.6 A1.6 1.6 0 0 1 4 18.4 V15.1 A1.6 1.6 0 0 1 5.6 13.5 Z M15.1 13.5 H18.4 A1.6 1.6 0 0 1 20 15.1 V18.4 A1.6 1.6 0 0 1 18.4 20 H15.1 A1.6 1.6 0 0 1 13.5 18.4 V15.1 A1.6 1.6 0 0 1 15.1 13.5 Z",
        "heart": "",
        "home": "M4 11 L12 4 L20 11 V20 H4 Z M10 20 V14 H14 V20",
        "image": "M5 5 H19 A2 2 0 0 1 21 7 V17 A2 2 0 0 1 19 19 H5 A2 2 0 0 1 3 17 V7 A2 2 0 0 1 5 5 Z M6.9 10 A1.6 1.6 0 1 0 10.1 10 A1.6 1.6 0 1 0 6.9 10 Z M21 16 L16 11 L5 19",
        "layers": "M12 4 L21 8.5 L12 13 L3 8.5 Z M3 12.5 L12 17 L21 12.5 M3 16.5 L12 21 L21 16.5",
        "list": "M9 6 H20 M9 12 H20 M9 18 H20 M4.5 6 H5 M4.5 12 H5 M4.5 18 H5",
        "lock": "M8 11 V8 A4 4 0 0 1 16 8 V11 M7 11 H17 A2 2 0 0 1 19 13 V19 A2 2 0 0 1 17 21 H7 A2 2 0 0 1 5 19 V13 A2 2 0 0 1 7 11 Z",
        "logout": "M10 4 H5 V20 H10 M9 12 H20 M16 8 L20 12 L16 16",
        "mail": "M5 5 H19 A2 2 0 0 1 21 7 V17 A2 2 0 0 1 19 19 H5 A2 2 0 0 1 3 17 V7 A2 2 0 0 1 5 5 Z M3.5 7 L12 13 L20.5 7",
        "moon": "M20 14.5 A8.5 8.5 0 1 1 9.5 4 A6.5 6.5 0 0 0 20 14.5 Z",
        "music": "M9 17.5 V6 L19 4 V15.5 M4.8 17.5 A2.2 2.2 0 1 0 9.2 17.5 A2.2 2.2 0 1 0 4.8 17.5 Z M14.8 15.5 A2.2 2.2 0 1 0 19.2 15.5 A2.2 2.2 0 1 0 14.8 15.5 Z",
        "next": "M6 6 L15 12 L6 18 Z M18 6 V18",
        "panel": "M5 4 H19 A2 2 0 0 1 21 6 V18 A2 2 0 0 1 19 20 H5 A2 2 0 0 1 3 18 V6 A2 2 0 0 1 5 4 Z M15 4 V20",
        "pause": "",
        "play": "",
        "power": "M7.5 6.5 A8 8 0 1 0 16.5 6.5 M12 3 V11",
        "prev": "M18 6 L9 12 L18 18 Z M6 6 V18",
        "pulse": "M3 12 H7 L10 5 L14 19 L17 12 H21",
        "rain": "M7.72 14.12 H16.75 A3.8 3.8 0 0 0 17.32 6.57 A5.22 5.22 0 0 0 7.34 5.67 A4.27 4.27 0 0 0 7.72 14.12 Z M8.5 17 L7.5 20.5 M12.5 17 L11.5 20.5 M16.5 17 L15.5 20.5",
        "repeat": "M4 11 V9 A3 3 0 0 1 7 6 H19 M16 3 L19 6 L16 9 M20 13 V15 A3 3 0 0 1 17 18 H5 M8 21 L5 18 L8 15",
        "restart": "M20 12 A8 8 0 1 1 17.5 6.2 M18 2.5 V6.5 H14",
        "search": "M4 10.5 A6.5 6.5 0 1 0 17 10.5 A6.5 6.5 0 1 0 4 10.5 Z M15.5 15.5 L20 20",
        "shuffle": "M3 7 H7 L17 17 H21 M3 17 H7 L10 14 M14 10 L17 7 H21 M18 4 L21 7 L18 10 M18 14 L21 17 L18 20",
        "sparkle": "M12 3 L13.8 10.2 L21 12 L13.8 13.8 L12 21 L10.2 13.8 L3 12 L10.2 10.2 Z M19 3 V6 M17.5 4.5 H20.5",
        "snow": "M7.72 14.12 H16.75 A3.8 3.8 0 0 0 17.32 6.57 A5.22 5.22 0 0 0 7.34 5.67 A4.27 4.27 0 0 0 7.72 14.12 Z M8 18 V18.01 M12 19.5 V19.51 M16 18 V18.01 M10 21.5 V21.51 M14 21.5 V21.51",
        "sort": "M7 4 V20 M4 17 L7 20 L10 17 M17 20 V4 M14 7 L17 4 L20 7",
        "storm": "M7.72 14.12 H16.75 A3.8 3.8 0 0 0 17.32 6.57 A5.22 5.22 0 0 0 7.34 5.67 A4.27 4.27 0 0 0 7.72 14.12 Z M13 15.5 L10.5 19 H13.5 L11.5 22.5",
        "sun": "M8 12 A4 4 0 1 0 16 12 A4 4 0 1 0 8 12 Z M12 2.5 V4.5 M12 19.5 V21.5 M2.5 12 H4.5 M19.5 12 H21.5 M5.3 5.3 L6.7 6.7 M17.3 17.3 L18.7 18.7 M5.3 18.7 L6.7 17.3 M17.3 6.7 L18.7 5.3",
        "term": "M5 7 L10 12 L5 17 M12.5 17 H19",
        "trash": "M4 7 H20 M9 7 V4.5 H15 V7 M6 7 L7 19.5 Q7.1 21 8.5 21 H15.5 Q16.9 21 17 19.5 L18 7 M10 11 V17 M14 11 V17",
        "upload": "M12 15 V4 M7 9 L12 4 L17 9 M5 20 H19",
        "video": "M5 6 H14 A2 2 0 0 1 16 8 V16 A2 2 0 0 1 14 18 H5 A2 2 0 0 1 3 16 V8 A2 2 0 0 1 5 6 Z M16 10 L21 7 V17 L16 14",
        "volume": "M4 9 H8 L13 5 V19 L8 15 H4 Z M16.5 9 A4 4 0 0 1 16.5 15",
        "wifi": "M2.5 9 A14 14 0 0 1 21.5 9 M5.5 12.5 A9.5 9.5 0 0 1 18.5 12.5 M8.5 16 A5 5 0 0 1 15.5 16"
    })
    readonly property var fills: ({
        "battery": "M5.3 9.3 H14.3 A1 1 0 0 1 15.3 10.3 V13.7 A1 1 0 0 1 14.3 14.7 H5.3 A1 1 0 0 1 4.3 13.7 V10.3 A1 1 0 0 1 5.3 9.3 Z",
        "drive": "M16 16.5 A1 1 0 1 0 18 16.5 A1 1 0 1 0 16 16.5 Z",
        "heart": "M12 20 L4.5 12.5 A4.5 4.5 0 0 1 12 6.5 A4.5 4.5 0 0 1 19.5 12.5 Z",
        "pause": "M7 5 H10 V19 H7 Z M14 5 H17 V19 H14 Z",
        "play": "M8 5 L19 12 L8 19 Z",
        "wifi": "M10.7 19.3 A1.3 1.3 0 1 0 13.3 19.3 A1.3 1.3 0 1 0 10.7 19.3 Z"
    })

    Shape {
        width: 24
        height: 24
        anchors.centerIn: parent
        scale: Math.min(glyph.width, glyph.height) / 24
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeColor: glyph.color
            strokeWidth: glyph.lineWidth
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: glyph.strokes[glyph.name] || "" }
        }
        ShapePath {
            strokeColor: "transparent"
            fillColor: glyph.color
            PathSvg { path: glyph.fills[glyph.name] || "" }
        }
    }
}
