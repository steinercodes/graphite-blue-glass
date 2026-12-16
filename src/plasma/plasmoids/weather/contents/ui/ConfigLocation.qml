pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kcmutils as KCM
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as Plasma5Support
import "Strings.js" as S

// Página "Local": busca a cidade em todos os provedores do motor de clima e grava a fonte.
KCM.SimpleKCM {
    id: page

    property string cfg_source
    property string cfg_sourceDefault
    property var providers: ({})   // provedor -> nome legível
    property var results: []
    property int pending: 0

    function search(text) {
        var query = text.trim();
        var ions = Object.keys(page.providers);
        if (query.length === 0 || ions.length === 0) {
            return;
        }
        page.results = [];
        page.pending = ions.length;
        timeout.restart();
        ions.forEach(function (ion) {
            engine.connectSource(ion + "|validate|" + query);
        });
    }

    WeatherData {
        id: weather
    }
    Plasma5Support.DataSource {
        id: engine
        engine: "weather"
        connectedSources: ["ions"]
        onNewData: function (source, data) {
            if (source === "ions") {
                const map = {};
                Object.keys(data).forEach(function (key) {
                    var parts = String(data[key]).split("|");
                    if (parts.length === 2) {
                        map[parts[1]] = parts[0];
                    }
                });
                page.providers = map;
                return;
            }
            if (source.indexOf("|validate|") !== -1) {
                const ion = source.split("|")[0];
                page.results = page.results.concat(weather.places(data["validate"], page.providers[ion]));
                page.pending = Math.max(0, page.pending - 1);
                disconnectSource(source);
            }
        }
    }
    // Um provedor fora do ar não deixa a busca girando para sempre.
    Timer {
        id: timeout
        interval: 20000
        onTriggered: page.pending = 0
    }

    Kirigami.FormLayout {
        QQC2.Label {
            Kirigami.FormData.label: S.t("Local atual:")
            text: page.cfg_source.length > 0 ? page.cfg_source.split("|")[2] : S.t("nenhum")
        }
        RowLayout {
            Kirigami.FormData.label: S.t("Buscar cidade:")

            QQC2.TextField {
                id: query
                placeholderText: S.t("Nome da cidade")
                Layout.fillWidth: true
                onAccepted: page.search(text)
            }
            QQC2.Button {
                text: S.t("Buscar")
                icon.name: "search"
                enabled: query.text.trim().length > 0 && Object.keys(page.providers).length > 0
                onClicked: page.search(query.text)
            }
        }
        QQC2.BusyIndicator {
            visible: page.pending > 0
            running: visible
        }
        QQC2.Label {
            visible: page.pending === 0 && page.results.length === 0 && query.text.length > 0
            text: S.t("Nenhum resultado. Tente outro nome.")
        }
        // Um Repeater direto no FormLayout gera erros no Kirigami; a coluna o envolve.
        ColumnLayout {
            visible: page.results.length > 0
            Kirigami.FormData.label: S.t("Resultados:")

            Repeater {
                model: page.results
                delegate: QQC2.RadioButton {
                    required property var modelData
                    // Lugares vêm do provedor, pela rede; o botão não tem textFormat, então os sinais de
                    // tag saem do texto mostrado (a fonte gravada fica intacta).
                    text: (modelData.place + " (" + modelData.provider + ")").replace(/[<>]/g, "")
                    checked: modelData.source === page.cfg_source
                    onToggled: {
                        if (checked) {
                            page.cfg_source = modelData.source;
                        }
                    }
                }
            }
        }
    }
}
