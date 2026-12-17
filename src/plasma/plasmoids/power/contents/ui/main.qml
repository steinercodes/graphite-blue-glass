pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.private.sessions as Sessions
import "Strings.js" as S

// Botão da ponta direita da barra: as ações da sessão, pelo módulo de sessões do Plasma
// (privado; o mesmo do lançador padrão, verificado no Plasma 6.8.4). Sair, reiniciar e desligar
// pedem confirmação do Plasma; bloquear, não.
PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    toolTipMainText: S.t("Sessão")
    toolTipSubText: S.t("Bloquear a tela, sair, reiniciar ou desligar")

    Sessions.SessionManagement {
        id: session
    }

    function run(action) {
        root.expanded = false;
        if (action === "lock") {
            session.lock();
        } else if (action === "logout") {
            session.requestLogout();
        } else if (action === "reboot") {
            session.requestReboot();
        } else if (action === "shutdown") {
            session.requestShutdown();
        }
    }

    compactRepresentation: BarButton {
        glyph: "gear"
        open: root.expanded
        onClicked: root.expanded = !root.expanded
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
    }
    fullRepresentation: PowerView {
        canLock: session.canLock
        canLogout: session.canLogout
        canReboot: session.canReboot
        canShutdown: session.canShutdown
        onTriggered: function (action) {
            root.run(action);
        }
        Layout.preferredWidth: 240
        Layout.preferredHeight: implicitHeight
    }
}
