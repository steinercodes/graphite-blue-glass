pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as Plasma5Support

// Dados pelo motor de clima do Plasma (o mesmo do widget de clima padrão). A fonte vem da
// configuração ("provedor|weather|lugar|id") e é atualizada a cada 30 minutos.
PlasmoidItem {
    id: root

    // Chave declarada em contents/config/main.xml. O mapa de configuração é dinâmico, e o
    // verificador de QML não conhece as chaves; o aviso fica desligado só nesta linha.
    readonly property string source: Plasmoid.configuration.source // qmllint disable missing-property
    readonly property bool imperial: Qt.locale().measurementSystem === Locale.ImperialUSSystem
    property var weatherData: null

    Plasmoid.backgroundHints: PlasmaCore.Types.StandardBackground
    preferredRepresentation: fullRepresentation

    WeatherData {
        id: parser
    }
    Plasma5Support.DataSource {
        engine: "weather"
        interval: 30 * 60 * 1000
        connectedSources: root.source.length > 0 ? [root.source] : []
        onNewData: function (source, data) {
            if (source === root.source) {
                root.weatherData = data;
            }
        }
    }
    onSourceChanged: root.weatherData = null

    fullRepresentation: WeatherView {
        configured: root.source.length > 0
        report: parser.summary(root.weatherData, root.imperial)
        onConfigure: Plasmoid.internalAction("configure").trigger()
        Layout.minimumWidth: 220
        Layout.minimumHeight: implicitHeight
    }
}
