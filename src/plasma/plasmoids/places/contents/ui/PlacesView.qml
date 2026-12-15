pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtCore

// Popup "Locais": pastas do usuário (XDG) e a lixeira, com ícones tingidos por tipo.
ColumnLayout {
    id: view

    signal opened(url location)

    readonly property Style style: Style {}
    readonly property var places: [
        { glyph: "home", color: style.cyan, label: "Pasta pessoal", location: StandardPaths.writableLocation(StandardPaths.HomeLocation) },
        { glyph: "desktop", color: style.blue, label: "Área de trabalho", location: StandardPaths.writableLocation(StandardPaths.DesktopLocation) },
        { glyph: "file", color: style.orange, label: "Documentos", location: StandardPaths.writableLocation(StandardPaths.DocumentsLocation) },
        { glyph: "download", color: style.cyan, label: "Downloads", location: StandardPaths.writableLocation(StandardPaths.DownloadLocation) },
        { glyph: "image", color: style.pink, label: "Imagens", location: StandardPaths.writableLocation(StandardPaths.PicturesLocation) },
        { glyph: "music", color: style.green, label: "Músicas", location: StandardPaths.writableLocation(StandardPaths.MusicLocation) },
        { glyph: "video", color: style.violet, label: "Vídeos", location: StandardPaths.writableLocation(StandardPaths.MoviesLocation) },
        { glyph: "trash", color: style.textMuted, label: "Lixeira", location: "trash:/" }
    ]

    spacing: 2

    Text {
        text: "Locais"
        color: view.style.textMuted
        font.family: view.style.uiFamily
        font.pointSize: view.style.smallSize
        Layout.leftMargin: 10
        Layout.bottomMargin: 4
    }
    Repeater {
        model: view.places
        delegate: MenuRow {
            required property var modelData
            glyph: modelData.glyph
            glyphColor: modelData.color
            label: modelData.label
            onActivated: view.opened(modelData.location)
            Layout.fillWidth: true
        }
    }
}
