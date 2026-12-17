import QtQuick
import org.kde.plasma.private.brightnesscontrolplugin as Brightness

// Brilho das telas e a pausa da Luz noturna pelo módulo do PowerDevil (o mesmo do applet de brilho
// do Plasma, verificado no Plasma 6.8.4). Fica num arquivo à parte, carregado por um Loader: sem o PowerDevil, só o brilho
// some das configurações rápidas.
Item {
    id: source

    readonly property var displays: control.isBrightnessAvailable ? control.displays : null

    Brightness.ScreenBrightnessControl {
        id: control
        isSilent: true
    }

    function setBrightness(displayName, value) {
        control.setBrightness(displayName, value);
    }
    // Pausa a Luz noturna, ou a retoma, como o applet do Plasma.
    function toggleNightLight() {
        Brightness.NightLightInhibitor.toggleInhibition();
    }
}
