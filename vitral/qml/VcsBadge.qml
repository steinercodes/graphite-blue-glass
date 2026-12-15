// Estado do item no Git (modificado, novo, não versionado, em conflito), como os selos do
// plugin de controle de versão do Dolphin. Itens sem mudança e fora de repositórios não têm selo.
import QtQuick

Rectangle {
    id: root
    required property var ui
    property string vcsState: ""
    property bool small: false
    readonly property var tints: ({
        "modified": "color.tint.orange",
        "staged": "color.tint.cyan",
        "added": "color.tint.green",
        "untracked": "color.text.muted",
        "conflict": "color.state.negative",
        "ignored": ""
    })
    visible: vcsState !== "" && vcsState !== "ignored"
    width: small ? 7 : 12
    height: width
    radius: width / 2
    color: visible ? ui.color(tints[vcsState]) : "transparent"
    border.width: small ? 1 : 2
    border.color: ui.color("color.surface.window")
}
