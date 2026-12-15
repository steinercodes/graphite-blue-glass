pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

// Conteúdo de um cartão: recuo até card_padding e altura natural, sem esticar.
// O Plasma arredonda o tamanho do widget para a grade da área de trabalho; a sobra
// fica dividida igualmente acima e abaixo, em vez de espalhada entre os itens.
Item {
    id: card

    default property alias content: column.data
    property int inset: style.cardInset
    property alias spacing: column.spacing

    readonly property Style style: Style {}

    implicitWidth: column.implicitWidth + 2 * inset
    implicitHeight: column.implicitHeight + 2 * inset

    ColumnLayout {
        id: column
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: card.inset
        anchors.verticalCenter: parent.verticalCenter
        spacing: card.style.gapWide
    }
}
