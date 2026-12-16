pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtCore
import "Strings.js" as S

// Popup "Locais": pastas do usuário (XDG) e a lixeira, com ícones tingidos por tipo.
ColumnLayout {
    id: view

    signal opened(url location)

    readonly property Style style: Style {}
    readonly property var places: [
        { glyph: "home", color: style.cyan, label: S.t("Pasta pessoal"), location: StandardPaths.writableLocation(StandardPaths.HomeLocation) },
        { glyph: "desktop", color: style.blue, label: S.t("Área de trabalho"), location: StandardPaths.writableLocation(StandardPaths.DesktopLocation) },
        { glyph: "file", color: style.orange, label: S.t("Documentos"), location: StandardPaths.writableLocation(StandardPaths.DocumentsLocation) },
        { glyph: "download", color: style.cyan, label: S.t("Downloads"), location: StandardPaths.writableLocation(StandardPaths.DownloadLocation) },
        { glyph: "image", color: style.pink, label: S.t("Imagens"), location: StandardPaths.writableLocation(StandardPaths.PicturesLocation) },
        { glyph: "music", color: style.green, label: S.t("Músicas"), location: StandardPaths.writableLocation(StandardPaths.MusicLocation) },
        { glyph: "video", color: style.violet, label: S.t("Vídeos"), location: StandardPaths.writableLocation(StandardPaths.MoviesLocation) },
        { glyph: "trash", color: style.textMuted, label: S.t("Lixeira"), location: "trash:/" }
    ]

    spacing: style.gapTight / 2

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
