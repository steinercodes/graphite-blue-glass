#include "tabmodel.h"

#include "foldermodel.h"

namespace
{
constexpr int MaxClosed = 20;
}

TabModel::TabModel(Factory factory, QObject *parent)
    : QAbstractListModel(parent)
    , m_factory(std::move(factory))
{
}

TabModel::~TabModel() = default;

int TabModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : int(m_tabs.size());
}

QHash<int, QByteArray> TabModel::roleNames() const
{
    return {
        {TitleRole, "title"},
        {PrimaryRole, "primary"},
        {SecondaryRole, "secondary"},
        {SplitRole, "split"},
    };
}

QVariant TabModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() >= m_tabs.size()) {
        return {};
    }
    const Tab &tab = m_tabs.at(index.row());
    switch (role) {
    case TitleRole:
        return (tab.secondaryActive && tab.secondary ? tab.secondary : tab.primary)->title();
    case PrimaryRole:
        return QVariant::fromValue<QObject *>(tab.primary);
    case SecondaryRole:
        return QVariant::fromValue<QObject *>(tab.secondary);
    case SplitRole:
        return tab.secondary != nullptr;
    }
    return {};
}

FolderModel *TabModel::create(const QUrl &url)
{
    FolderModel *folder = m_factory(this);
    connect(folder, &FolderModel::urlChanged, this, [this, folder] {
        titleChanged(folder);
        if (folder == activeFolder()) {
            Q_EMIT activeUrlChanged();
        }
    });
    connect(folder, &FolderModel::newTabRequested, this, [this](const QUrl &target) {
        openTab(target, false);
    });
    folder->setUrl(url);
    return folder;
}

void TabModel::dispose(FolderModel *folder)
{
    if (folder) {
        disconnect(folder, nullptr, this, nullptr);
        // A QML pode ainda ter ligações para ele neste ciclo do laço de eventos.
        folder->deleteLater();
    }
}

int TabModel::tabOf(const FolderModel *folder) const
{
    for (int i = 0; i < m_tabs.size(); ++i) {
        if (m_tabs.at(i).primary == folder || m_tabs.at(i).secondary == folder) {
            return i;
        }
    }
    return -1;
}

void TabModel::titleChanged(const FolderModel *folder)
{
    const int row = tabOf(folder);
    if (row >= 0) {
        Q_EMIT dataChanged(index(row), index(row), {TitleRole});
    }
}

FolderModel *TabModel::activeFolder() const
{
    if (m_current < 0 || m_current >= m_tabs.size()) {
        return nullptr;
    }
    const Tab &tab = m_tabs.at(m_current);
    return tab.secondaryActive && tab.secondary ? tab.secondary : tab.primary;
}

FolderModel *TabModel::otherFolder() const
{
    if (m_current < 0 || m_current >= m_tabs.size() || !m_tabs.at(m_current).secondary) {
        return nullptr;
    }
    const Tab &tab = m_tabs.at(m_current);
    return tab.secondaryActive ? tab.primary : tab.secondary;
}

bool TabModel::split() const
{
    return m_current >= 0 && m_current < m_tabs.size() && m_tabs.at(m_current).secondary;
}

QList<FolderModel *> TabModel::folders() const
{
    QList<FolderModel *> result;
    for (const Tab &tab : m_tabs) {
        result.append(tab.primary);
        if (tab.secondary) {
            result.append(tab.secondary);
        }
    }
    return result;
}

void TabModel::setCurrent(int index)
{
    if (index < 0 || index >= m_tabs.size() || index == m_current) {
        return;
    }
    m_current = index;
    Q_EMIT currentChanged();
    Q_EMIT activeChanged();
    Q_EMIT activeUrlChanged();
}

void TabModel::openTab(const QUrl &url, bool activate)
{
    const int row = m_tabs.isEmpty() ? 0 : m_current + 1;
    beginInsertRows({}, row, row);
    m_tabs.insert(row, Tab{create(url), nullptr, false});
    endInsertRows();
    Q_EMIT countChanged();
    if (m_current >= row) {
        ++m_current; // a aba atual andou uma posição
        Q_EMIT currentChanged();
    }
    if (activate || m_current < 0) {
        setCurrent(row);
    }
}

void TabModel::closeTab(int index)
{
    if (index < 0 || index >= m_tabs.size()) {
        return;
    }
    if (m_tabs.size() == 1) {
        Q_EMIT lastTabClosed();
        return;
    }
    const Tab tab = m_tabs.at(index);
    QList<QUrl> urls{tab.primary->url()};
    if (tab.secondary) {
        urls.append(tab.secondary->url());
    }
    m_closed.append(urls);
    if (m_closed.size() > MaxClosed) {
        m_closed.removeFirst();
    }
    const bool wasCurrent = index == m_current;
    beginRemoveRows({}, index, index);
    m_tabs.removeAt(index);
    if (index < m_current || (wasCurrent && m_current >= m_tabs.size())) {
        --m_current;
    }
    endRemoveRows();
    dispose(tab.primary);
    dispose(tab.secondary);
    Q_EMIT countChanged();
    Q_EMIT closedChanged();
    Q_EMIT currentChanged();
    Q_EMIT activeChanged();
    Q_EMIT activeUrlChanged();
}

void TabModel::reopenClosed()
{
    if (m_closed.isEmpty()) {
        return;
    }
    const QList<QUrl> urls = m_closed.takeLast();
    Q_EMIT closedChanged();
    openTab(urls.first());
    if (urls.size() > 1) {
        Tab &tab = m_tabs[m_current];
        tab.secondary = create(urls.at(1));
        Q_EMIT dataChanged(index(m_current), index(m_current), {SecondaryRole, SplitRole});
        Q_EMIT activeChanged();
    }
}

void TabModel::moveTab(int from, int to)
{
    if (from < 0 || from >= m_tabs.size() || to < 0 || to >= m_tabs.size() || from == to) {
        return;
    }
    // beginMoveRows quer o destino como a posição antes da qual a linha entra.
    beginMoveRows({}, from, from, {}, to > from ? to + 1 : to);
    m_tabs.move(from, to);
    endMoveRows();
    if (m_current == from) {
        m_current = to;
    } else if (from < m_current && to >= m_current) {
        --m_current;
    } else if (from > m_current && to <= m_current) {
        ++m_current;
    }
    Q_EMIT currentChanged();
}

void TabModel::next()
{
    if (m_tabs.size() > 1) {
        setCurrent((m_current + 1) % int(m_tabs.size()));
    }
}

void TabModel::previous()
{
    if (m_tabs.size() > 1) {
        setCurrent((m_current - 1 + int(m_tabs.size())) % int(m_tabs.size()));
    }
}

void TabModel::toggleSplit()
{
    if (m_current < 0) {
        return;
    }
    Tab &tab = m_tabs[m_current];
    if (!tab.secondary) {
        tab.secondary = create(tab.primary->url());
        tab.secondaryActive = true;
    } else {
        // Fecha o painel ativo; o outro fica sozinho.
        FolderModel *closing = tab.secondaryActive ? tab.secondary : tab.primary;
        if (!tab.secondaryActive) {
            tab.primary = tab.secondary;
        }
        tab.secondary = nullptr;
        tab.secondaryActive = false;
        dispose(closing);
    }
    Q_EMIT dataChanged(index(m_current), index(m_current), {PrimaryRole, SecondaryRole, SplitRole, TitleRole});
    Q_EMIT activeChanged();
    Q_EMIT activeUrlChanged();
}

void TabModel::setActive(FolderModel *folder)
{
    const int row = tabOf(folder);
    if (row < 0) {
        return;
    }
    Tab &tab = m_tabs[row];
    const bool secondary = tab.secondary == folder;
    if (row == m_current && tab.secondaryActive == secondary) {
        return;
    }
    tab.secondaryActive = secondary;
    Q_EMIT dataChanged(index(row), index(row), {TitleRole});
    if (row != m_current) {
        setCurrent(row);
    } else {
        Q_EMIT activeChanged();
        Q_EMIT activeUrlChanged();
    }
}
