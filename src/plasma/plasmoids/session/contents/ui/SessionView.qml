pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Popup "Sistema": aplicativos do sistema (as ações da sessão ficam no botão da ponta direita,
// org.graphiteblue.power).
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
}
