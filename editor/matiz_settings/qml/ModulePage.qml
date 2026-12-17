// Um módulo do KDE dentro da moldura do Matiz (ADR 0020), com Padrões, Restaurar e Aplicar.
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property Ui ui
    required property var module
    property bool canGoBack: false
    signal back()

    spacing: ui.geometry.spacing_unit * 4

    PageHeader {
        ui: root.ui
        title: root.module.name
        description: root.module.description
        // Uma página que o módulo abriu por cima volta para a dele; senão, para a lista.
        canGoBack: root.canGoBack || panel.host.currentIndex > 0
        onBack: panel.host.currentIndex > 0 ? panel.host.back() : root.back()
        Layout.fillWidth: true
    }
    KcmPanel {
        id: panel
        ui: root.ui
        module: root.module.path
        Layout.fillWidth: true
        Layout.fillHeight: true
    }
}
