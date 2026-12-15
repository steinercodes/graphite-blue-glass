#include "filemanagerservice.h"

#include "foldermodel.h"
#include "operations.h"
#include "tabmodel.h"

#include <QDir>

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
        const QUrl url(uri);
        if (!url.isValid() || url.scheme().isEmpty()) {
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

void FileManagerService::replacePlaceholder(int before)
{
    if (!m_placeholder) {
        return;
    }
    m_placeholder = false;
    // As abas que já existiam antes do pedido (só a provisória do --daemon).
    for (int i = 0; i < before && m_tabs->count() > 1; ++i) {
        m_tabs->closeTab(0);
    }
}

void FileManagerService::openFolders(const QList<QUrl> &folders, const QString &token)
{
    const int before = m_tabs->count();
    for (const QUrl &folder : folders) {
        if (folder.isValid()) {
            m_tabs->openTab(folder, true);
        }
    }
    if (m_tabs->count() > before) {
        replacePlaceholder(before);
    }
    m_raise(token);
}

void FileManagerService::ShowFolders(const QStringList &uriList, const QString &startUpId)
{
    QList<QUrl> folders;
    for (const QString &uri : uriList) {
        const QUrl url(uri);
        if (url.isValid() && !url.scheme().isEmpty()) {
            folders.append(url);
        }
    }
    openFolders(folders, startUpId);
}

void FileManagerService::ShowItems(const QStringList &uriList, const QString &startUpId)
{
    const int before = m_tabs->count();
    for (const auto &[folder, items] : groupByFolder(uriList)) {
        m_tabs->openTab(folder, true);
        m_tabs->activeFolder()->showItems(items);
    }
    if (m_tabs->count() > before) {
        replacePlaceholder(before);
    }
    m_raise(startUpId);
}

void FileManagerService::ShowItemProperties(const QStringList &uriList, const QString &startUpId)
{
    Q_UNUSED(startUpId) // o diálogo de propriedades é uma janela própria, ativada pelo KDE
    QList<QUrl> urls;
    for (const QString &uri : uriList) {
        const QUrl url(uri);
        if (url.isValid() && !url.scheme().isEmpty()) {
            urls.append(url);
        }
    }
    m_operations->properties(urls);
}
