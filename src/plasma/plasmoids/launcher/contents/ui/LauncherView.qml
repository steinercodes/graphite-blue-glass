pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "Strings.js" as S

// Painel do lançador: busca, abas de categoria, grade de aplicativos e rodapé com o modo.
// Não conhece o Plasma: recebe modelos com os papéis `display`, `description` e `decoration`
// (os do lançador do Plasma) e avisa por sinais o que abrir. Assim roda fora da sessão nos testes.
//
// Como no Spotlight do macOS: durante a busca, a linha das abas vira a linha de opções, com o
// endereço digitado ("Ir para https://kde.org", "Abrir /etc"), se houver, e a busca na web
// ("Pesquisar em <buscador> por <texto>"), que abrem no navegador e nos apps padrão.
//
// Teclado: digitar busca; setas andam pela grade (esquerda e direita só com a busca vazia) e,
// da primeira linha para cima, chegam às opções, onde esquerda e direita trocam entre elas; Tab e
// Shift+Tab trocam de aba; Enter abre o item marcado (sem aplicativo encontrado, a primeira
// opção); Ctrl+Enter busca na web; Esc limpa a busca e, vazia, fecha.
Item {
    id: view

    // [{ label: "Todos", model: ... }, ...]; a primeira é a de todos os aplicativos.
    property var tabs: []
    // Resultados da busca (um modelo) ou null.
    property var results: null
    // Falso enquanto os resultados ainda são de outra busca: o modelo de busca do Plasma mantém os
    // anteriores até a busca nova terminar (verificado no Plasma 6.8.4).
    property bool resultsReady: true
    // Opções da linha: modelos de um item (os do Plasma, já com o texto pronto) ou null, e se já
    // são da busca atual, como em `resultsReady`. `location`: o endereço digitado; `web`: a busca
    // na web, com o buscador no texto.
    property var location: null
    property bool locationReady: true
    property var web: null
    property bool webReady: true
    readonly property bool hasLocation: query.length > 0 && location !== null && location.count > 0
    readonly property bool hasWeb: query.length > 0 && web !== null && web.count > 0
    readonly property var options: (hasLocation ? ["location"] : []).concat(hasWeb ? ["web"] : [])
    readonly property bool optionsReady: locationReady && webReady
    // A opção marcada pelas setas (-1: nenhuma); sem aplicativo encontrado, a primeira fica marcada.
    property int optionIndex: -1
    readonly property string markedOption: optionIndex >= 0 && optionIndex < options.length ? options[optionIndex]
        : resultsReady && grid.count === 0 && options.length > 0 ? options[0] : ""
    // Enter numa opção antes de a busca dela terminar: "first", "location" ou "web".
    property string pendingOption: ""
    property alias query: input.text
    property int currentTab: 0
    readonly property int columns: 3
    readonly property var currentModel: query.length > 0 ? results
        : tabs.length > 0 ? tabs[Math.min(currentTab, tabs.length - 1)].model : null
    readonly property alias currentIndex: grid.currentIndex
    readonly property alias count: grid.count
    // O item marcado só aparece depois que o teclado foi usado ou com algo buscado.
    property bool navigated: false
    readonly property bool marked: navigated || query.length > 0
    // Enter apertado antes de a busca terminar: abre o primeiro resultado quando ela terminar.
    property bool pendingLaunch: false

    // `url`: o endereço do item (o .desktop de um app ou de uma página das Configurações).
    signal launched(var model, int row, string url)
    // `kind`: "location" ou "web".
    signal optionLaunched(string kind)
    // `actions`: a lista de ações do item (papel actionList), ou null.
    signal menuRequested(var model, int row, var actions, Item item)
    signal closeRequested()

    readonly property Style style: Style {}
    readonly property int cellWidth: 224
    readonly property int cellHeight: 64
    readonly property int visibleRows: 4

    implicitWidth: columns * cellWidth + 2 * style.gap
    // Busca, abas, quatro linhas da grade, rodapé e as três linhas divisórias.
    implicitHeight: header.Layout.preferredHeight + strip.Layout.preferredHeight + visibleRows * cellHeight
        + 2 * style.gap + footer.Layout.preferredHeight + 3

    // Ao abrir: busca vazia, primeira aba, nada marcado, foco na busca.
    function reset() {
        input.text = "";
        currentTab = 0;
        navigated = false;
        grid.currentIndex = 0;
        grid.positionViewAtBeginning();
        input.forceActiveFocus();
    }

    // Anda `delta` itens na grade, sem sair dela.
    function move(delta) {
        if (grid.count === 0) {
            return;
        }
        navigated = true;
        grid.currentIndex = Math.max(0, Math.min(grid.count - 1, grid.currentIndex + delta));
        grid.positionViewAtIndex(grid.currentIndex, GridView.Contain);
    }

    // Próxima ou anterior aba, dando a volta.
    function cycleTab(step) {
        if (tabs.length > 0) {
            selectTab((currentTab + step + tabs.length) % tabs.length);
        }
    }

    function selectTab(index) {
        currentTab = index;
        grid.currentIndex = 0;
        grid.positionViewAtBeginning();
        tabBar.positionViewAtIndex(index, ListView.Contain);
    }

    // Seta para cima: da primeira linha da grade (ou sem grade) para as opções.
    function up() {
        if (optionIndex < 0 && options.length > 0 && (grid.count === 0 || grid.currentIndex < columns)) {
            optionIndex = 0;
        } else if (optionIndex < 0) {
            move(-columns);
        }
    }

    function down() {
        if (optionIndex >= 0) {
            optionIndex = -1;
            navigated = true;
        } else {
            move(columns);
        }
    }

    // Esquerda e direita: entre as opções marcadas; na grade, só com a busca vazia (senão movem o
    // cursor do texto). Devolve se tratou a tecla.
    function side(step) {
        if (optionIndex >= 0) {
            optionIndex = Math.max(0, Math.min(options.length - 1, optionIndex + step));
            return true;
        }
        if (query.length === 0) {
            move(step);
            return true;
        }
        return false;
    }

    // Enter: o item marcado; sem nada marcado, não abre um item escondido.
    function launchCurrent() {
        if (query.length > 0 && !resultsReady) {
            pendingLaunch = true;
        } else if (markedOption !== "") {
            launchOption(optionIndex >= 0 ? markedOption : "first");
        } else if (marked && grid.count > 0 && grid.currentIndex >= 0) {
            launched(currentModel, grid.currentIndex, grid.currentItem ? (grid.currentItem as AppCard).url : "");
        }
    }

    // Enter com Ctrl busca na web; sem, abre o item marcado.
    function enter(modifiers) {
        if (modifiers & Qt.ControlModifier) {
            launchOption("web");
        } else {
            launchCurrent();
        }
    }

    // Uma opção da busca atual ("first": a primeira que houver); se o Plasma ainda as monta, abre
    // quando terminar, com as opções da busca nova.
    function launchOption(kind) {
        if (query.length === 0) {
            return;
        }
        if (!optionsReady) {
            pendingOption = kind;
            return;
        }
        const chosen = kind === "first" ? options[0] : kind;
        if (options.indexOf(chosen) !== -1) {
            optionLaunched(chosen);
        }
    }

    onQueryChanged: {
        grid.currentIndex = 0;
        navigated = false;
        optionIndex = -1;
        pendingLaunch = false;
        pendingOption = "";
    }
    onResultsReadyChanged: {
        if (resultsReady && pendingLaunch) {
            pendingLaunch = false;
            grid.currentIndex = 0;
            launchCurrent();
        }
    }
    onOptionsReadyChanged: {
        if (optionsReady && pendingOption !== "") {
            const kind = pendingOption;
            pendingOption = "";
            launchOption(kind);
        }
    }
    // O painel existe desde que o widget carrega, oculto: começa no mesmo estado de quando abre.
    Component.onCompleted: reset()

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Busca.
        Item {
            id: header
            Layout.fillWidth: true
            Layout.preferredHeight: view.style.controlHeight + 2 * view.style.gap + 4

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: view.style.gapWide
                anchors.rightMargin: view.style.gapWide
                spacing: view.style.gap

                Glyph {
                    name: "search"
                    color: view.style.textSecondary
                    Layout.preferredWidth: 18
                    Layout.preferredHeight: 18
                }
                TextInput {
                    id: input
                    Layout.fillWidth: true
                    color: view.style.text
                    selectionColor: view.style.accent
                    selectedTextColor: view.style.textOnAccent
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.uiSize + 2
                    clip: true
                    focus: true

                    Text {
                        anchors.fill: parent
                        visible: input.text.length === 0
                        text: S.t("Buscar aplicativos, configurações ou na web…")
                        color: view.style.textMuted
                        elide: Text.ElideRight
                        font: input.font
                    }

                    Keys.onUpPressed: view.up()
                    Keys.onDownPressed: view.down()
                    Keys.onLeftPressed: function (event) {
                        event.accepted = view.side(-1);
                    }
                    Keys.onRightPressed: function (event) {
                        event.accepted = view.side(1);
                    }
                    Keys.onTabPressed: view.cycleTab(1)
                    Keys.onBacktabPressed: view.cycleTab(-1)
                    Keys.onReturnPressed: function (event) {
                        view.enter(event.modifiers);
                    }
                    Keys.onEnterPressed: function (event) {
                        view.enter(event.modifiers);
                    }
                    Keys.onEscapePressed: {
                        if (input.text.length > 0) {
                            input.text = "";
                        } else {
                            view.closeRequested();
                        }
                    }
                }
                Text {
                    text: "ESC"
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize - 1
                    font.letterSpacing: 1
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1
            color: view.style.borderSubtle
        }

        // Faixa entre a busca e a grade: as abas ou, durante a busca, a busca na web.
        Item {
            id: strip
            Layout.fillWidth: true
            Layout.preferredHeight: view.style.controlHeight + view.style.gap * 2

            // Abas: as categorias do menu do sistema, na ordem dele. Apagadas durante a busca.
            ListView {
                id: tabBar
                anchors.fill: parent
                visible: view.options.length === 0
                leftMargin: view.style.gapWide - view.style.gap / 2
                rightMargin: leftMargin
                orientation: ListView.Horizontal
                spacing: view.style.gapTight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                opacity: view.query.length > 0 ? 0.4 : 1
                enabled: view.query.length === 0
                model: view.tabs

                delegate: Item {
                    id: tab
                    required property var modelData
                    required property int index
                    readonly property bool current: index === view.currentTab

                    width: tabLabel.implicitWidth + 2 * view.style.gapWide
                    height: tabBar.height

                    Rectangle {
                        anchors.centerIn: parent
                        width: parent.width
                        height: view.style.controlHeight - 4
                        radius: view.style.radiusSmall + 2
                        color: tab.current ? view.style.active : tabMouse.containsMouse ? view.style.cardRaised : "transparent"
                    }
                    Text {
                        id: tabLabel
                        anchors.centerIn: parent
                        text: tab.modelData.label
                        textFormat: Text.PlainText
                        color: tab.current || tabMouse.containsMouse ? view.style.text : view.style.textSecondary
                        font.family: view.style.uiFamily
                        font.pointSize: view.style.smallSize + 1
                        font.weight: tab.current ? Font.DemiBold : Font.Normal
                    }
                    MouseArea {
                        id: tabMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: view.selectTab(tab.index)
                    }
                }
            }

            // Opções: o texto do Plasma ("Ir para https://kde.org", "Pesquisar em DuckDuckGo por …"),
            // lado a lado.
            Row {
                x: view.style.gap
                width: strip.width - 2 * view.style.gap
                height: strip.height
                spacing: view.style.gapTight

                Repeater {
                    model: view.options

                    delegate: Item {
                        id: option
                        required property string modelData
                        readonly property bool isWeb: modelData === "web"
                        readonly property bool current: view.markedOption === modelData

                        width: (strip.width - 2 * view.style.gap - view.style.gapTight * (view.options.length - 1))
                            / view.options.length
                        height: strip.height

                        Rectangle {
                            anchors.fill: parent
                            anchors.topMargin: view.style.gapTight
                            anchors.bottomMargin: view.style.gapTight
                            radius: view.style.radiusMedium
                            color: option.current || optionMouse.containsMouse ? view.style.active : "transparent"
                        }
                        // O primeiro (e único) item do modelo da opção.
                        Repeater {
                            model: option.isWeb ? view.web : view.location

                            delegate: RowLayout {
                                id: line
                                required property int index
                                required property var model

                                visible: index === 0
                                x: view.style.gap
                                width: option.width - 2 * view.style.gap
                                height: option.height
                                spacing: view.style.gap

                                Glyph {
                                    visible: option.isWeb
                                    name: "globe"
                                    color: view.style.blue
                                    Layout.preferredWidth: 18
                                    Layout.preferredHeight: 18
                                }
                                Kirigami.Icon {
                                    visible: !option.isWeb
                                    source: line.model.decoration ?? ""
                                    Layout.preferredWidth: 18
                                    Layout.preferredHeight: 18
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: line.model.display ?? ""
                                    textFormat: Text.PlainText
                                    color: view.style.text
                                    elide: Text.ElideRight
                                    font.family: view.style.uiFamily
                                    font.pointSize: view.style.uiSize
                                }
                                Text {
                                    visible: option.isWeb
                                    text: "Ctrl+Enter"
                                    color: view.style.textMuted
                                    font.family: view.style.uiFamily
                                    font.pointSize: view.style.smallSize - 1
                                }
                            }
                        }
                        MouseArea {
                            id: optionMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: view.launchOption(option.modelData)
                        }
                    }
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1
            color: view.style.borderSubtle
        }

        // Grade.
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            GridView {
                id: grid
                anchors.fill: parent
                anchors.margins: view.style.gap
                cellWidth: view.cellWidth
                cellHeight: view.cellHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                keyNavigationEnabled: false
                highlightFollowsCurrentItem: false
                model: view.currentModel
                // Os resultados da busca chegam depois da troca de modelo, com a grade vazia (índice -1):
                // marca o primeiro quando chegam, para Enter abri-lo.
                onCountChanged: {
                    if (currentIndex < 0 && count > 0) {
                        currentIndex = 0;
                    }
                }

                delegate: AppCard {
                    required property var model
                    required property int index
                    width: grid.cellWidth
                    height: grid.cellHeight
                    iconSource: model.decoration ?? ""
                    title: model.display ?? ""
                    description: model.description ?? ""
                    url: model.url !== undefined ? String(model.url) : ""
                    highlighted: GridView.isCurrentItem && view.marked && view.markedOption === ""
                    onClicked: view.launched(view.currentModel, index, url)
                    onMenuRequested: view.menuRequested(view.currentModel, index, model.actionList ?? null, this)
                }
            }
            Text {
                anchors.centerIn: parent
                visible: view.query.length > 0 && view.resultsReady && grid.count === 0
                text: S.t("Nada encontrado para “%1”").arg(view.query)
                textFormat: Text.PlainText
                color: view.style.textMuted
                font.family: view.style.uiFamily
                font.pointSize: view.style.uiSize
            }
        }

        // Rodapé.
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1
            color: view.style.borderSubtle
        }
        Item {
            id: footer
            Layout.fillWidth: true
            Layout.preferredHeight: view.style.controlHeight + view.style.gapTight

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: view.style.gapWide
                anchors.rightMargin: view.style.gapWide
                spacing: view.style.gapTight

                Glyph {
                    name: "sparkle"
                    color: view.style.violet
                    lineWidth: 1.5
                    Layout.preferredWidth: 14
                    Layout.preferredHeight: 14
                }
                Text {
                    text: S.t("Modo visual:")
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                }
                Text {
                    text: view.style.modeTitle
                    color: view.style.text
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                    font.weight: Font.DemiBold
                }
                Item {
                    Layout.fillWidth: true
                }
                Text {
                    text: S.t("Enter para abrir")
                    color: view.style.textMuted
                    font.family: view.style.uiFamily
                    font.pointSize: view.style.smallSize
                }
                Glyph {
                    name: "arrow-right"
                    color: view.style.textMuted
                    Layout.preferredWidth: 12
                    Layout.preferredHeight: 12
                }
            }
        }
    }
}
