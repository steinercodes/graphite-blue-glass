#include "filemanagerservice.h"

#include "foldermodel.h"
#include "operations.h"
#include "tabmodel.h"

#include <QDir>
#include <QFileInfo>

FileManagerService::FileManagerService(TabModel *tabs, Operations *operations, std::function<void(const QString &)> raise, QObject *parent)
    : QObject(parent)
    , m_tabs(tabs)
    , m_operations(operations)
    , m_raise(std::move(raise))
{
}

QList<std::pair<QUrl, QList<QUrl>>> FileManagerService::groupByFolder(const QStringList &uris)
{
    QList<std::pair<QUrl, QList<QUrl>>> groups;
    for (const QString &uri : uris) {
        const QUrl url = urlFromRequest(uri);
        if (!url.isValid()) {
            continue;
        }
        const QUrl item = url.adjusted(QUrl::StripTrailingSlash);
        const QUrl folder = item.adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash);
        auto group = std::find_if(groups.begin(), groups.end(), [&folder](const auto &entry) {
            return entry.first == folder;
        });
        if (group == groups.end()) {
            groups.append({folder, {item}});
        } else if (!group->second.contains(item)) {
            group->second.append(item);
        }
    }
    return groups;
}

QUrl FileManagerService::urlFromArgument(const QString &argument, const QString &workingDirectory)
{
    return QUrl::fromUserInput(argument, workingDirectory.isEmpty() ? QDir::currentPath() : workingDirectory, QUrl::AssumeLocalFile);
}

QUrl FileManagerService::urlFromRequest(const QString &uri)
{
    if (uri.startsWith(QLatin1Char('/'))) {
        return QUrl::fromLocalFile(uri);
    }
    const QUrl url(uri);
    return url.isValid() && !url.scheme().isEmpty() ? url : QUrl();
}

void FileManagerService::setPlaceholder(bool placeholder)
{
    m_placeholder = placeholder ? m_tabs->activeFolder() : nullptr;
}

void FileManagerService::finishRequest(bool opened, const QString &token)
{
    if (FolderModel *placeholder = m_placeholder) {
        m_placeholder.clear();
        for (int index = 0; opened && index < m_tabs->count(); ++index) {
            // folders() traz também os painéis divididos: a aba é achada pelo painel principal.
            if (m_tabs->data(m_tabs->index(index), TabModel::PrimaryRole).value<QObject *>() == placeholder) {
                if (m_tabs->count() > 1) {
                    m_tabs->closeTab(index);
                }
                break;
            }
        }
    }
    m_raise(token);
}

void FileManagerService::openArgument(TabModel *tabs, const QUrl &url)
{
    if (url.isLocalFile() && QFileInfo(url.toLocalFile()).isFile()) {
        const QUrl item = url.adjusted(QUrl::StripTrailingSlash);
        tabs->openTab(item.adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash), true);
        tabs->activeFolder()->showItems({item});
    } else {
        tabs->openTab(url, true);
    }
}

void FileManagerService::openArguments(const QList<QUrl> &urls, const QString &token)
{
    const int before = m_tabs->count();
    for (const QUrl &url : urls) {
        if (url.isValid()) {
            openArgument(m_tabs, url);
        }
    }
    finishRequest(m_tabs->count() > before, token);
}

void FileManagerService::ShowFolders(const QStringList &uriList, const QString &startUpId)
{
    const int before = m_tabs->count();
    for (const QString &uri : uriList) {
        const QUrl url = urlFromRequest(uri);
        if (url.isValid()) {
            m_tabs->openTab(url, true);
        }
    }
    finishRequest(m_tabs->count() > before, startUpId);
}

void FileManagerService::ShowItems(const QStringList &uriList, const QString &startUpId)
{
    const int before = m_tabs->count();
    for (const auto &[folder, items] : groupByFolder(uriList)) {
        m_tabs->openTab(folder, true);
        m_tabs->activeFolder()->showItems(items);
    }
    finishRequest(m_tabs->count() > before, startUpId);
}

void FileManagerService::ShowItemProperties(const QStringList &uriList, const QString &startUpId)
{
    Q_UNUSED(startUpId) // o diálogo de propriedades é uma janela própria, ativada pelo KDE
    QList<QUrl> urls;
    for (const QString &uri : uriList) {
        const QUrl url = urlFromRequest(uri);
        if (url.isValid()) {
            urls.append(url);
        }
    }
    m_operations->properties(urls);
}
