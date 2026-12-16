pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Uma linha de token: rótulo, controle conforme o tipo (vindo do esquema de validação),
// botão de voltar ao padrão e o problema de validação, se houver. A linha não é recriada
// a cada edição: `info` é relido quando `revision` muda.
ColumnLayout {
    id: row

    required property var editor
    required property string path
    required property int revision
    required property bool readOnly
    // `revision` entra na expressão só para reavaliá-la a cada edição.
    readonly property var info: row.revision >= 0 ? row.editor.field(row.path) : ({})

    function commit(value, merge) {
        row.editor.setValue(row.path, value, merge);
    }

    spacing: Kirigami.Units.smallSpacing
    Layout.fillWidth: true

    RowLayout {
        spacing: Kirigami.Units.largeSpacing
        Layout.fillWidth: true

        QQC2.Label {
            text: row.info.label
            font.weight: row.info.changed ? Font.DemiBold : Font.Normal
            elide: Text.ElideRight
            Layout.preferredWidth: Kirigami.Units.gridUnit * 11
        }

        Loader {
            id: control
            enabled: !row.readOnly
            Layout.fillWidth: true
            sourceComponent: {
                switch (row.info.kind) {
                case "color":
                    return colorEditor;
                case "choice":
                    return choiceEditor;
                case "int":
                    return intEditor;
                case "number":
                    return numberEditor;
                case "bool":
                    return boolEditor;
                case "list":
                    return listEditor;
                default:
                    return textEditor;
                }
            }
        }

        QQC2.ToolButton {
            icon.name: "edit-undo"
            enabled: row.info.changed && !row.readOnly
            opacity: row.info.changed ? 1 : 0.3
            display: QQC2.AbstractButton.IconOnly
            text: i18n.t("Voltar ao padrão")
            QQC2.ToolTip.text: i18n.t("Voltar ao padrão: %1").arg(row.info.defaultValue)
            QQC2.ToolTip.visible: hovered
            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            onClicked: row.editor.reset(row.path)
        }
    }

    QQC2.Label {
        visible: row.info.issue.length > 0
        text: row.info.issue
        color: Kirigami.Theme.negativeTextColor
        wrapMode: Text.Wrap
        font: Kirigami.Theme.smallFont
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit * 11 + Kirigami.Units.largeSpacing
    }

    Component {
        id: colorEditor

        RowLayout {
            spacing: Kirigami.Units.smallSpacing

            Rectangle {
                implicitWidth: Kirigami.Units.gridUnit * 1.5
                implicitHeight: implicitWidth
                radius: Kirigami.Units.cornerRadius
                color: row.info.resolved || "transparent"
                border.color: Kirigami.Theme.disabledTextColor

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: picker.open()
                }
            }
            QQC2.TextField {
                text: row.info.value
                font.family: "monospace"
                Layout.fillWidth: true
                onEditingFinished: if (text !== row.info.value) row.commit(text, false)
            }
            ColorDialog {
                id: picker
                selectedColor: row.info.resolved || "#000000"
                onAccepted: row.commit(selectedColor.toString().toUpperCase(), false)
            }
        }
    }

    Component {
        id: choiceEditor

        QQC2.ComboBox {
            model: row.info.options
            currentIndex: row.info.options.indexOf(row.info.value)
            onActivated: index => row.commit(row.info.options[index], false)
        }
    }

    Component {
        id: intEditor

        QQC2.SpinBox {
            from: row.info.minimum
            to: row.info.maximum
            value: row.info.value
            editable: true
            onValueModified: row.commit(value, true)
        }
    }

    Component {
        id: numberEditor

        RowLayout {
            QQC2.Slider {
                from: row.info.minimum
                to: row.info.maximum
                stepSize: 0.01
                value: row.info.value
                Layout.fillWidth: true
                onMoved: row.commit(value, true)
            }
            QQC2.Label {
                text: Number(row.info.value).toFixed(2)
                font.family: "monospace"
            }
        }
    }

    Component {
        id: boolEditor

        QQC2.Switch {
            checked: row.info.value
            onToggled: row.commit(checked, false)
        }
    }

    Component {
        id: listEditor

        QQC2.TextArea {
            text: row.info.value
            font.family: "monospace"
            wrapMode: TextEdit.NoWrap
            placeholderText: i18n.t("um item por linha")
            onEditingFinished: if (text !== row.info.value) row.commit(text, false)
        }
    }

    Component {
        id: textEditor

        QQC2.TextField {
            text: row.info.value
            onEditingFinished: if (text !== row.info.value) row.commit(text, false)
        }
    }
}
