pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.workspace.dbus as DBus
import org.kde.taskmanager as TaskManager
import "Strings.js" as S

// Dock pelo modelo de tarefas do Plasma (org.kde.taskmanager, o mesmo do gerenciador de
// tarefas padrão; verificado no Plasma 6.8.4): atalhos fixos e janelas agrupadas por app.
PlasmoidItem {
    id: root

    readonly property Style style: Style {}
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    readonly property string edge: {
        switch (Plasmoid.location) {
        case PlasmaCore.Types.LeftEdge:
            return "left";
        case PlasmaCore.Types.RightEdge:
            return "right";
        case PlasmaCore.Types.TopEdge:
            return "top";
        default:
            return "bottom";
        }
    }

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    TaskManager.TasksModel {
        id: tasks
        sortMode: TaskManager.TasksModel.SortManual
        groupMode: TaskManager.TasksModel.GroupApplications
        groupInline: false
        separateLaunchers: false
        launchInPlace: true
        // Chave declarada em contents/config/main.xml (mapa dinâmico).
        launcherList: Plasmoid.configuration.launchers // qmllint disable missing-property
        onLauncherListChanged: Plasmoid.configuration.launchers = launcherList // qmllint disable missing-property
    }

    // Clique: abre o app fixo, alterna minimizar na janela ativa, ou passa para a próxima
    // janela de um app com várias.
    function activate(row, task) {
        const index = tasks.makeModelIndex(row);
        if (task.IsGroupParent) {
            let next = 0;
            for (let child = 0; child < task.ChildCount; child++) {
                if (tasks.data(tasks.makeModelIndex(row, child), TaskManager.AbstractTasksModel.IsActive)) {
                    next = (child + 1) % task.ChildCount;
                }
            }
            tasks.requestActivate(tasks.makeModelIndex(row, next));
        } else if (task.IsWindow && task.IsActive) {
            tasks.requestToggleMinimized(index);
        } else {
            tasks.requestActivate(index);
        }
    }

    function openLauncher() {
        DBus.SessionBus.asyncCall({
            service: "org.kde.plasmashell",
            path: "/PlasmaShell",
            iface: "org.kde.PlasmaShell",
            member: "activateLauncherMenu",
            arguments: []
        });
    }

    PlasmaExtras.Menu {
        id: menu

        property int row: -1
        property var task: null
        readonly property url launcher: task ? task.LauncherUrlWithoutIcon : ""
        // launcherPosition() é uma função: sem ler launcherList aqui, o rótulo não acompanharia
        // um "Fixar" feito com o menu aberto para o mesmo item.
        readonly property bool pinned: {
            void tasks.launcherList; // qmllint disable missing-property
            return row >= 0 && tasks.launcherPosition(launcher) !== -1;
        }

        placement: PlasmaExtras.Menu.TopPosedLeftAlignedPopup

        PlasmaExtras.MenuItem {
            text: S.t("Nova janela")
            icon: "window-new"
            onClicked: tasks.requestNewInstance(tasks.makeModelIndex(menu.row))
        }
        PlasmaExtras.MenuItem {
            text: menu.pinned ? S.t("Remover do dock") : S.t("Fixar no dock")
            icon: menu.pinned ? "window-unpin" : "window-pin"
            onClicked: {
                if (menu.pinned) {
                    tasks.requestRemoveLauncher(menu.launcher);
                } else {
                    tasks.requestAddLauncher(menu.launcher);
                }
            }
        }
        PlasmaExtras.MenuItem {
            separator: true
        }
        PlasmaExtras.MenuItem {
            text: menu.task && menu.task.IsGroupParent ? S.t("Fechar todas") : S.t("Fechar")
            icon: "window-close"
            visible: menu.task !== null && menu.task.IsWindow === true
            onClicked: tasks.requestClose(tasks.makeModelIndex(menu.row))
        }
    }

    fullRepresentation: GridLayout {
        flow: root.vertical ? GridLayout.TopToBottom : GridLayout.LeftToRight
        rows: root.vertical ? -1 : 1
        columns: root.vertical ? 1 : -1
        rowSpacing: root.style.gap
        columnSpacing: root.style.gap
        Layout.minimumWidth: implicitWidth
        Layout.minimumHeight: implicitHeight
        Layout.preferredWidth: implicitWidth
        Layout.preferredHeight: implicitHeight

        Tile {
            glyph: "grid"
            glyphColor: root.style.violet
            label: S.t("Aplicativos")
            edge: root.edge
            onClicked: root.openLauncher()
        }
        Repeater {
            model: tasks
            delegate: Tile {
                id: item
                required property int index
                required property var model
                iconSource: model.decoration
                label: model.AppName || ""
                open: model.IsWindow === true
                active: model.IsActive === true
                attention: model.IsDemandingAttention === true
                edge: root.edge
                onClicked: root.activate(index, model)
                onMiddleClicked: tasks.requestNewInstance(tasks.makeModelIndex(index))
                onMenuRequested: {
                    menu.row = index;
                    menu.task = model;
                    menu.visualParent = item;
                    menu.openRelative();
                }
            }
        }
        // Separador entre os apps e a lixeira, alinhado ao cartão (fora da faixa do indicador).
        Rectangle {
            color: root.style.borderStrong
            Layout.preferredWidth: root.vertical ? root.style.dockSize / 2 : 1
            Layout.preferredHeight: root.vertical ? 1 : root.style.dockSize / 2
            Layout.alignment: Qt.AlignCenter
        }
        Tile {
            glyph: "trash"
            glyphColor: root.style.textSecondary
            label: S.t("Lixeira")
            edge: root.edge
            onClicked: Qt.openUrlExternally("trash:/")
        }
    }
}
