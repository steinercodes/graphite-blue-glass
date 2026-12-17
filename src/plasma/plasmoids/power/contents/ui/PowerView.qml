pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Popup do botão de sessão: bloquear, sair, reiniciar e desligar (o que a sessão permite).
ColumnLayout {
    id: view

    property bool canLock: true
    property bool canLogout: true
    property bool canReboot: true
    property bool canShutdown: true

    signal triggered(string action)

    readonly property Style style: Style {}

    spacing: style.gapTight / 2

    Repeater {
        model: [
            { glyph: "lock", color: view.style.textSecondary, label: S.t("Bloquear a tela"), action: "lock", shown: view.canLock },
            { glyph: "logout", color: view.style.textSecondary, label: S.t("Sair…"), action: "logout", shown: view.canLogout },
            { glyph: "restart", color: view.style.textSecondary, label: S.t("Reiniciar…"), action: "reboot", shown: view.canReboot },
            { glyph: "power", color: view.style.red, label: S.t("Desligar…"), action: "shutdown", shown: view.canShutdown }
        ]
        delegate: MenuRow {
            required property var modelData
            objectName: "power-" + modelData.action
            visible: modelData.shown
            glyph: modelData.glyph
            glyphColor: modelData.color
            label: modelData.label
            onActivated: view.triggered(modelData.action)
            Layout.fillWidth: true
        }
    }
}
