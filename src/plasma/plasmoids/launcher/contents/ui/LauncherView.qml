pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "Strings.js" as S

// Painel do lançador: busca, abas de categoria, grade de aplicativos e rodapé com o modo.
// Não conhece o Plasma: recebe modelos com os papéis `display`, `description` e `decoration`
// (os do lançador do Plasma) e avisa por sinais o que abrir. Assim roda fora da sessão nos testes.
//
// Teclado: digitar busca; setas andam pela grade (esquerda e direita só com a busca vazia);
// Tab e Shift+Tab trocam de aba; Enter abre o item marcado; Esc limpa a busca e, vazia, fecha.
Item {
    id: view

    // [{ label: "Todos", model: ... }, ...]; a primeira é a de todos os aplicativos.
    property var tabs: []
    // Resultados da busca (um modelo) ou null.
    property var results: null
    // Falso enquanto os resultados ainda são de outra busca: o modelo de busca do Plasma mantém os
    // anteriores até a busca nova terminar (verificado no Plasma 6.8.4).
    property bool resultsReady: true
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

    signal launched(var model, int row)
    // `actions`: a lista de ações do item (papel actionList), ou null.
    signal menuRequested(var model, int row, var actions, Item item)
    signal closeRequested()

    readonly property Style style: Style {}
    readonly property int cellWidth: 224
    readonly property int cellHeight: 64
    readonly property int visibleRows: 4

    implicitWidth: columns * cellWidth + 2 * style.gap
    // Busca, abas, quatro linhas da grade, rodapé e as três linhas divisórias.
    implicitHeight: header.Layout.preferredHeight + tabBar.Layout.preferredHeight + visibleRows * cellHeight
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

    // Abre o item marcado; sem nada marcado, não abre um item escondido.
    function launchCurrent() {
        if (query.length > 0 && !resultsReady) {
            pendingLaunch = true;
        } else if (marked && grid.count > 0 && grid.currentIndex >= 0) {
            launched(currentModel, grid.currentIndex);
        }
    }

    onQueryChanged: {
        grid.currentIndex = 0;
        navigated = false;
        pendingLaunch = false;
    }
    onResultsReadyChanged: {
        if (resultsReady && pendingLaunch) {
            pendingLaunch = false;
            grid.currentIndex = 0;
            launchCurrent();
        }
    }
    // O painel pode ser criado já aberto (na primeira vez): começa do mesmo jeito.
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
                        text: S.t("Buscar aplicativos, ferramentas ou configurações…")
                        color: view.style.textMuted
                        elide: Text.ElideRight
                        font: input.font
                    }

                    Keys.onUpPressed: view.move(-view.columns)
                    Keys.onDownPressed: view.move(view.columns)
                    Keys.onLeftPressed: function (event) {
                        if (input.text.length === 0) {
                            view.move(-1);
                        } else {
                            event.accepted = false;
                        }
                    }
                    Keys.onRightPressed: function (event) {
                        if (input.text.length === 0) {
                            view.move(1);
                        } else {
                            event.accepted = false;
                        }
                    }
                    Keys.onTabPressed: view.cycleTab(1)
                    Keys.onBacktabPressed: view.cycleTab(-1)
                    Keys.onReturnPressed: view.launchCurrent()
                    Keys.onEnterPressed: view.launchCurrent()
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

        // Abas: as categorias do menu do sistema, na ordem dele. Somem durante a busca.
        ListView {
            id: tabBar
            Layout.fillWidth: true
            Layout.preferredHeight: view.style.controlHeight + view.style.gap * 2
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
                    highlighted: GridView.isCurrentItem && view.marked
                    onClicked: view.launched(view.currentModel, index)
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
