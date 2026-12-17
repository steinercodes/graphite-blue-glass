pragma ComponentBehavior: Bound

import QtQuick
import org.kde.draganddrop as DragDrop
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import "Notices.js" as Notices
import "Tray.js" as Tray

// Um item da bandeja, na barra ou no painel da seta: o ícone do app (ou o glifo de um item do
// Matiz), com destaque ao passar o mouse e um ponto quando o app pede atenção. Arrastável entre a
// barra e o painel: o arrasto leva a própria célula (`trayKey`) e a chave num tipo do Matiz
// (Tray.DRAG_TYPE), e quem recebe só aceita células.
// O item (`entry`) tem `key`, `source`, `status`, `icon`, `attentionIcon`, `title`, `subtitle`,
// `isMenu`, `builtin` e `glyph`.
Item {
    id: cell

    property var entry: null
    property int iconSize: 16
    property bool open: false
    readonly property string trayKey: entry ? entry.key : ""
    readonly property bool attention: entry !== null && entry.status === Tray.NEEDS_ATTENTION
    readonly property bool hot: mouse.containsMouse || open
    // Sendo arrastado agora.
    readonly property bool dragging: drag.dragActive

    signal pressed(int button)
    signal scrolled(int delta)

    readonly property Style style: Style {}

    function iconOf(value) {
        return typeof value === "string" || !value ? Notices.iconSource(value, "application-x-executable") : value;
    }
    // Clique: esquerdo abre o app, o do meio a ação secundária, o direito o menu.
    function press(button) {
        cell.pressed(button);
    }

    objectName: "app-" + trayKey
    implicitWidth: 28
    implicitHeight: 24

    // O dado vai na cópia que o arrasto faz ao começar: precisa estar gravado antes.
    onTrayKeyChanged: drag.mimeData.setData(Tray.DRAG_TYPE, trayKey)
    Component.onCompleted: drag.mimeData.setData(Tray.DRAG_TYPE, trayKey)

    DragDrop.DragArea {
        id: drag
        objectName: "drag"
        anchors.fill: parent
        delegate: cell
        supportedActions: Qt.MoveAction
        defaultAction: Qt.MoveAction
        mimeData.source: cell

        Rectangle {
            anchors.fill: parent
            radius: cell.style.radiusSmall
            color: cell.hot ? cell.style.active : "transparent"
        }
        // Ícones simbólicos ganham a cor do texto do tema, como os glifos ao lado.
        Kirigami.Icon {
            visible: cell.entry !== null && !cell.entry.builtin
            anchors.centerIn: parent
            width: cell.iconSize
            height: cell.iconSize
            // Um nome de ícone que é um endereço da rede nunca é buscado (Notices.iconSource); um
            // ícone que o app mandou como imagem (QIcon) vem como está.
            source: !cell.entry || cell.entry.builtin ? ""
                  : cell.iconOf(cell.attention && cell.entry.attentionIcon ? cell.entry.attentionIcon : cell.entry.icon)
            color: cell.hot ? cell.style.text : cell.style.textSecondary
        }
        Glyph {
            visible: cell.entry !== null && cell.entry.builtin === true
            anchors.centerIn: parent
            width: cell.iconSize
            height: cell.iconSize
            name: cell.entry ? cell.entry.glyph || "" : ""
            color: cell.hot ? cell.style.text : cell.style.textSecondary
        }
        Rectangle {
            objectName: "attention"
            visible: cell.attention
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 3
            width: 6
            height: 6
            radius: 3
            color: cell.style.accent
        }
        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            mainText: cell.entry ? Notices.plain(cell.entry.title || cell.entry.key) : ""
            // O de um item do Matiz (o texto copiado) é mostrado como é; o de um app pode ter marcas.
            subText: !cell.entry ? "" : cell.entry.builtin ? String(cell.entry.subtitle || "").replace(/\s+/g, " ").trim()
                   : Notices.plain(cell.entry.subtitle)
            textFormat: Text.PlainText
            active: !cell.open
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
            property real wheelRest: 0
            onClicked: function (event) {
                cell.press(event.button);
            }
            // Passos inteiros de 120, como a roda; touchpads somam frações até um passo.
            onWheel: function (event) {
                wheelRest += event.angleDelta.y;
                const steps = Math.trunc(wheelRest / 120);
                if (steps !== 0) {
                    wheelRest -= steps * 120;
                    cell.scrolled(steps * 120);
                }
            }
        }
    }
}
