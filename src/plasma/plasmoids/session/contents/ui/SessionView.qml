pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Popup "Sistema": aplicativos do sistema e ações da sessão.
ColumnLayout {
    id: view

    signal triggered(string action)

    readonly property Style style: Style {}

    spacing: style.gapTight / 2

    Repeater {
        model: [
            { glyph: "gear", color: view.style.textSecondary, label: S.t("Configurações do Sistema"), action: "settings" },
            { glyph: "pulse", color: view.style.violet, label: S.t("Monitor do Sistema"), action: "monitor" },
            { glyph: "term", color: view.style.green, label: S.t("Terminal"), action: "terminal" }
        ]
        delegate: MenuRow {
            required property var modelData
            glyph: modelData.glyph
            glyphColor: modelData.color
            label: modelData.label
            onActivated: view.triggered(modelData.action)
            Layout.fillWidth: true
        }
    }
    Rectangle {
        color: view.style.borderSubtle
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        Layout.topMargin: view.style.gapTight
        Layout.bottomMargin: view.style.gapTight
    }
    Repeater {
        model: [
            { glyph: "lock", color: view.style.textSecondary, label: S.t("Bloquear a tela"), action: "lock" },
            { glyph: "logout", color: view.style.textSecondary, label: S.t("Sair…"), action: "logout" },
            { glyph: "restart", color: view.style.textSecondary, label: S.t("Reiniciar…"), action: "reboot" },
            { glyph: "power", color: view.style.red, label: S.t("Desligar…"), action: "shutdown" }
        ]
        delegate: MenuRow {
            required property var modelData
            glyph: modelData.glyph
            glyphColor: modelData.color
            label: modelData.label
            onActivated: view.triggered(modelData.action)
            Layout.fillWidth: true
        }
    }
}
