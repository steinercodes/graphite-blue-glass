pragma ComponentBehavior: Bound

import QtQuick
import org.kde.plasma.private.volume as Vol
import "Sound.js" as Sound

// Som pelo módulo do Plasma para o PulseAudio (o mesmo do ícone de volume padrão, verificado no
// Plasma 6.8.4): a saída e a entrada em uso, a lista de saídas e a opção "volume acima de 100%".
// Fica num arquivo à parte, carregado por um Loader: sem o plasma-pa, só o som some das
// configurações rápidas.
Item {
    id: source

    readonly property var sink: Vol.PreferredDevice.sink
    readonly property var mic: Vol.PreferredDevice.source
    readonly property var sinks: sinkModel
    readonly property bool overAmplify: config.overAmplify

    Vol.SinkModel {
        id: sinkModel
    }
    SoundConfig {
        id: config
    }
    component Output: QtObject {
        required property var model
        readonly property var device: model.PulseObject ?? null
    }
    Instantiator {
        id: outputs
        model: sinkModel
        delegate: Output {}
    }

    // Desligar a opção traz de volta a 100% toda saída que estava acima disso, não só a em uso: o
    // controle não mostra mais que 100%, e trocar de saída não pode trazer um som mais alto.
    function setOverAmplify(on) {
        config.setOverAmplify(on);
        if (on) {
            return;
        }
        for (let i = 0; i < outputs.count; i++) {
            const output = outputs.objectAt(i) as Output;
            const device = output ? output.device : null;
            if (device && device.volumeWritable && device.volume > Sound.NORMAL_VOLUME) {
                device.volume = Sound.NORMAL_VOLUME;
            }
        }
    }
}
