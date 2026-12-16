import QtQuick
import org.kde.plasma.core as PlasmaCore

// Janela do lançador: moldura do tema, sempre no centro de `area` (a tela da barra).
// Antes da primeira abertura, o Dialog mede 0×0: o tamanho só vem ao ficar visível (verificado no
// Plasma 6.8.4). Por isso o centro usa, até lá, o tamanho do conteúdo mais a moldura, que já se
// sabem; e volta ao centro se o tamanho ou a tela mudarem com a janela aberta.
PlasmaCore.Dialog {
    id: dialog

    property rect area
    // As margens da moldura (left, top, right, bottom); o Dialog as declara só como QObject.
    readonly property var frame: margins

    location: PlasmaCore.Types.Floating
    flags: Qt.WindowStaysOnTopHint
    backgroundHints: PlasmaCore.Dialog.StandardBackground
    visible: false

    function center() {
        const w = width > 0 ? width : (mainItem ? mainItem.width : 0) + frame.left + frame.right;
        const h = height > 0 ? height : (mainItem ? mainItem.height : 0) + frame.top + frame.bottom;
        x = Math.round(area.x + Math.max(0, (area.width - w) / 2));
        y = Math.round(area.y + Math.max(0, (area.height - h) / 2));
    }

    function centerAndShow() {
        center();
        visible = true;
    }

    onWidthChanged: if (visible) center()
    onHeightChanged: if (visible) center()
    onAreaChanged: if (visible) center()
}
