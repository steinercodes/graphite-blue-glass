pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Página Aplicar: o estado de cada parte do tema e os botões de aplicar e desfazer. Toda ação passa
// pelo plano do instalador (janela de confirmação em Main.qml); o que é do sistema pede a senha pelo
// pkexec. As regras ficam no Python (matiz_editor.actions e bridge); aqui só se apresenta.
ColumnLayout {
    id: page

    required property var editor
    // O modo das ações Instalar: o instalado, ou Glass numa instalação nova.
    property string mode: editor.installedMode !== "" ? editor.installedMode : "glass"
    readonly property var desktopItems: editor.items.filter(item => !item.system)
    readonly property var systemItems: editor.items.filter(item => item.system)

    spacing: Kirigami.Units.largeSpacing
    Component.onCompleted: editor.refreshStatus()

    component ItemRow: RowLayout {
        id: row

        required property var modelData

        spacing: Kirigami.Units.largeSpacing
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: !row.modelData.known ? "?" : row.modelData.applied ? i18n.t("Aplicado") : "—"
            color: row.modelData.applied ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.disabledTextColor
            font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.gridUnit * 5
            Accessible.name: row.modelData.applied ? i18n.t("aplicado") : i18n.t("não aplicado")
        }
        ColumnLayout {
            spacing: 0
            Layout.fillWidth: true

            QQC2.Label {
                text: row.modelData.title
                font.weight: Font.DemiBold
                Layout.fillWidth: true
            }
            QQC2.Label {
                text: row.modelData.summary
                wrapMode: Text.Wrap
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                Layout.fillWidth: true
            }
        }
        QQC2.Button {
            objectName: "apply-" + row.modelData.key
            text: row.modelData.applyLabel
            icon.name: row.modelData.system ? "object-locked" : "dialog-ok-apply"
            enabled: !page.editor.busy && !page.editor.dirty && row.modelData.canApply
            QQC2.ToolTip.text: row.modelData.canApply ? i18n.t("Mostra o plano antes de aplicar") : i18n.t("Instale o tema primeiro")
            QQC2.ToolTip.visible: hovered
            onClicked: page.editor.prepare(row.modelData.key, "apply", page.mode)
        }
        QQC2.Button {
            objectName: "revert-" + row.modelData.key
            text: row.modelData.revertLabel
            icon.name: "edit-undo"
            visible: row.modelData.canRevert
            enabled: !page.editor.busy && !page.editor.dirty
            onClicked: page.editor.prepare(row.modelData.key, "revert", page.mode)
        }
    }

    Kirigami.Heading {
        level: 2
        text: i18n.t("Aplicar no desktop")
        Layout.margins: Kirigami.Units.largeSpacing
        Layout.bottomMargin: 0
    }
    QQC2.Label {
        text: i18n.t("Cada ação gera o tema com a sobreposição gravada e mostra o plano antes de mudar qualquer coisa. O instalador faz backup do que troca, e Desfazer volta ao que havia antes. O que é do sistema (a tela de login) pede a senha de administrador.")
        wrapMode: Text.Wrap
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
    }
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
        visible: page.editor.dirty
        type: Kirigami.MessageType.Warning
        text: i18n.t("Há alterações não salvas. Salve antes de aplicar: o que vai para o desktop é o que está gravado.")
    }
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
        // Outro tema instalado: as partes da pasta pessoal vêm dele; Instalar troca de tema.
        visible: page.editor.installedTheme !== "" && page.editor.installedTheme !== page.editor.theme
        type: Kirigami.MessageType.Information
        text: page.editor.installedTheme === "?"
            ? i18n.t("O tema instalado é o Graphite Blue, de antes dos temas do Matiz. Instalar troca pelo %1, reaplica o que estiver aplicado e mantém os pontos de volta; as outras partes ficam disponíveis depois.")
                .arg(page.editor.themeName)
            : i18n.t("O tema instalado é outro (%1). Instalar troca pelo %2, reaplica o que estiver aplicado e mantém os pontos de volta; as outras partes ficam disponíveis depois.")
                .arg(page.editor.installedTheme).arg(page.editor.themeName)
    }
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
        visible: page.editor.statusError.length > 0
        type: Kirigami.MessageType.Warning
        text: page.editor.statusError
    }
    RowLayout {
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: i18n.t("Modo ao instalar:")
        }
        QQC2.ButtonGroup {
            id: modes
        }
        Repeater {
            model: [["glass", "Glass"], ["solid", "Solid"]]
            delegate: QQC2.Button {
                required property var modelData
                text: modelData[1]
                checkable: true
                checked: page.mode === modelData[0]
                QQC2.ButtonGroup.group: modes
                onClicked: page.mode = modelData[0]
            }
        }
        Item {
            Layout.fillWidth: true
        }
        QQC2.BusyIndicator {
            running: page.editor.busy
            visible: running
            Layout.preferredHeight: Kirigami.Units.gridUnit * 1.5
        }
        QQC2.Button {
            text: i18n.t("Atualizar estado")
            icon.name: "view-refresh"
            enabled: !page.editor.busy
            onClicked: page.editor.refreshStatus()
        }
    }

    Kirigami.Heading {
        level: 3
        text: i18n.t("Na sua sessão")
        Layout.leftMargin: Kirigami.Units.largeSpacing
    }
    Repeater {
        model: page.desktopItems
        delegate: ItemRow {}
    }

    Kirigami.Heading {
        level: 3
        text: i18n.t("No sistema (pede a senha de administrador)")
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.topMargin: Kirigami.Units.largeSpacing
    }
    QQC2.Label {
        text: page.editor.loginStatus
        visible: text.length > 0
        wrapMode: Text.Wrap
        color: Kirigami.Theme.disabledTextColor
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
    }
    Repeater {
        model: page.systemItems
        delegate: ItemRow {}
    }
    QQC2.Label {
        // Os comandos ficam fora do texto traduzido.
        text: i18n.t("Se o login gráfico não aparecer depois de trocar para o SDDM: Ctrl+Alt+F3, entre com seu usuário e rode %1; depois, %2.")
            .arg("sudo systemctl enable --force plasmalogin.service").arg("sudo reboot")
        wrapMode: Text.Wrap
        font: Kirigami.Theme.smallFont
        color: Kirigami.Theme.disabledTextColor
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
    }

    Kirigami.Heading {
        level: 3
        text: i18n.t("Saída do último comando")
        visible: page.editor.log.length > 0
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.topMargin: Kirigami.Units.largeSpacing
    }
    QQC2.TextArea {
        objectName: "log"
        text: page.editor.log
        visible: text.length > 0
        readOnly: true
        wrapMode: Text.Wrap
        font.family: "monospace"
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.largeSpacing
        Layout.rightMargin: Kirigami.Units.largeSpacing
        Layout.bottomMargin: Kirigami.Units.largeSpacing
    }
}
