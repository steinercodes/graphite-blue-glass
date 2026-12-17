import QtQuick

// A opção de som do sistema "volume acima de 100%" (RaiseMaximumVolume no plasmaparc), a mesma do
// applet de volume do Plasma: mudar aqui muda lá, e o contrário. O GlobalConfig do Plasma é criado
// a partir de texto porque o qmllint não conhece a base dele (KConfigSkeleton, sem descrição de
// tipos no Plasma 6.8.4) e avisa num lugar que nenhum comentário alcança; o tipo existe e carrega.
QtObject {
    id: config

    property var store: null
    readonly property bool overAmplify: store !== null && store.raiseMaximumVolume === true

    function setOverAmplify(on) {
        config.store.raiseMaximumVolume = on;
        config.store.save();
    }

    Component.onCompleted: {
        config.store = Qt.createQmlObject("import org.kde.plasma.private.volume\nGlobalConfig {}", config,
                                          "SoundConfig");
    }
}
