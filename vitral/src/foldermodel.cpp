#include "foldermodel.h"

#include "dircounter.h"
#include "gitstatus.h"
#include "text.h"

#include <KDirLister>
#include <KDirModel>
#include <KIO/Job>
#include <KIO/PreviewJob>
#include <KIO/UDSEntry>

#include <QDir>
#include <QFileInfo>
#include <QMimeDatabase>
#include <QUrlQuery>

using namespace Vitral;

namespace
{
bool isLocalDir(const KFileItem &item)
{
    return item.isDir() && item.isLocalFile();
}

const QSet<QString> &previewMimeTypes()
{
    // Tipos com miniatura pelos plugins instalados (os mesmos do Dolphin). Calculado uma vez.
    static const QSet<QString> types = [] {
        const QStringList list = KIO::PreviewJob::supportedMimeTypes();
        return QSet<QString>(list.cbegin(), list.cend());
    }();
    return types;
}

// "~/Projetos/site" no lugar de "/home/fulano/Projetos/site".
QString shortPath(const QString &path)
{
    const QString home = QDir::homePath();
    if (path == home) {
        return QStringLiteral("~");
    }
    return path.startsWith(home + QLatin1Char('/')) ? QLatin1Char('~') + path.mid(home.size()) : path;
}

bool isRoot(const QUrl &url)
{
    const QUrl up = KIO::upUrl(url);
    return up.isEmpty() || up.adjusted(QUrl::StripTrailingSlash) == url.adjusted(QUrl::StripTrailingSlash);
}

QString rootLabel(const QUrl &url)
{
    if (url.scheme() == QLatin1String("trash")) {
        return QStringLiteral("Lixeira");
    }
    if (url.isLocalFile()) {
        return QStringLiteral("Raiz");
    }
    return url.host().isEmpty() ? url.scheme() : url.host();
}

QString crumbGlyph(const QUrl &url)
{
    if (url.scheme() == QLatin1String("trash")) {
        return QStringLiteral("trash");
    }
    if (!url.isLocalFile()) {
        return QStringLiteral("network");
    }
    if (url.toLocalFile() == QDir::homePath()) {
        return QStringLiteral("home");
    }
    return isRoot(url) ? QStringLiteral("drive") : QStringLiteral("folder");
}

bool previewable(const KFileItem &item)
{
    if (item.isDir()) {
        return false;
    }
    const QMimeType mime = item.currentMimeType();
    const QSet<QString> &types = previewMimeTypes();
    if (types.contains(mime.name())) {
        return true;
    }
    // Os plugins anunciam famílias, como "image/*".
    const QString family = mime.name().section(QLatin1Char('/'), 0, 0) + QStringLiteral("/*");
    return types.contains(family);
}
} // namespace

FolderModel::FolderModel(QObject *parent)
    : KDirSortFilterProxyModel(parent)
    , m_dirModel(new KDirModel(this))
    , m_counter(new DirCounter(this))
    , m_git(new GitStatus(this))
    , m_selection(this)
{
    KDirLister *lister = m_dirModel->dirLister();
    // Tipo MIME só pela extensão durante a listagem, como o Dolphin: abrir uma pasta grande
    // não lê o conteúdo de cada arquivo.
    lister->setDelayedMimeTypes(true);
    lister->setAutoErrorHandlingEnabled(false);
    setSourceModel(m_dirModel);
    setSortFoldersFirst(true);
    setSortHiddenFilesLast(false);
    setDynamicSortFilter(true);
    sort(KDirModel::Name, Qt::AscendingOrder);

    connect(lister, &KCoreDirLister::started, this, [this] {
        m_loading = true;
        m_error.clear();
        Q_EMIT loadingChanged();
    });
    connect(lister, &KCoreDirLister::completed, this, [this] {
        m_loading = false;
        Q_EMIT loadingChanged();
        if (!m_restoreSelection.isEmpty()) {
            selectUrls(m_restoreSelection);
            m_restoreSelection.clear();
        }
    });
    connect(lister, &KCoreDirLister::canceled, this, [this] {
        m_loading = false;
        Q_EMIT loadingChanged();
    });
    connect(lister, &KCoreDirLister::jobError, this, [this](KIO::Job *job) {
        m_loading = false;
        m_error = job->errorString();
        Q_EMIT loadingChanged();
    });
    // Uma subpasta mudou: a contagem dela vale de novo.
    connect(lister, &KCoreDirLister::refreshItems, this, [this](const QList<std::pair<KFileItem, KFileItem>> &items) {
        for (const auto &pair : items) {
            if (isLocalDir(pair.second)) {
                m_counter->invalidate(pair.second.localPath());
            }
        }
    });
    connect(m_counter, &DirCounter::counted, this, &FolderModel::onCounted);
    // Arquivos criados, apagados ou alterados mudam o estado no Git.
    connect(lister, &KCoreDirLister::itemsAdded, m_git, &GitStatus::refresh);
    connect(lister, &KCoreDirLister::itemsDeleted, m_git, &GitStatus::refresh);
    connect(lister, &KCoreDirLister::refreshItems, m_git, &GitStatus::refresh);
    connect(m_git, &GitStatus::changed, this, [this] {
        if (rowCount() > 0) {
            Q_EMIT dataChanged(index(0, 0), index(rowCount() - 1, 0), {VcsRole});
        }
        Q_EMIT vcsChanged();
    });
    connect(&m_selection, &QItemSelectionModel::selectionChanged, this, &FolderModel::onSelection);
    for (auto signal : {&QAbstractItemModel::rowsInserted, &QAbstractItemModel::rowsRemoved}) {
        connect(this, signal, this, [this] {
            Q_EMIT countChanged();
            Q_EMIT selectionChanged();
            checkPending();
        });
    }
    connect(this, &QAbstractItemModel::modelReset, this, [this] {
        m_anchor = QPersistentModelIndex();
        Q_EMIT countChanged();
        Q_EMIT selectionChanged();
    });
}

FolderModel::~FolderModel() = default;

QHash<int, QByteArray> FolderModel::roleNames() const
{
    return {
        {NameRole, "name"},
        {UrlRole, "url"},
        {IsDirRole, "isDir"},
        {IsHiddenRole, "isHidden"},
        {IsLinkRole, "isLink"},
        {GlyphRole, "glyph"},
        {TintRole, "tint"},
        {KindLabelRole, "kindLabel"},
        {IconNameRole, "iconName"},
        {SubtitleRole, "subtitle"},
        {SizeTextRole, "sizeText"},
        {ModifiedTextRole, "modifiedText"},
        {SelectedRole, "selected"},
        {PreviewableRole, "previewable"},
        {PreviewKeyRole, "previewKey"},
        {VcsRole, "vcs"},
    };
}

QString FolderModel::subtitle(const KFileItem &item) const
{
    if (isTrash()) {
        // O worker trash: põe o caminho original no primeiro campo extra.
        const QString original = item.entry().stringValue(KIO::UDSEntry::UDS_EXTRA);
        if (!original.isEmpty()) {
            const QString folder = QFileInfo(original).path();
            const QString home = QDir::homePath();
            if (folder == home) {
                return QStringLiteral("De: ~");
            }
            return QStringLiteral("De: ") + (folder.startsWith(home + QLatin1Char('/')) ? QLatin1Char('~') + folder.mid(home.size()) : folder);
        }
    }
    if (isSearch()) {
        const QUrl parent = item.url().adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash);
        return QStringLiteral("Em: ") + (parent.isLocalFile() ? shortPath(parent.toLocalFile()) : parent.toDisplayString());
    }
    return item.isDir() ? countText(item) : formatSize(qint64(item.size()));
}

QString FolderModel::countText(const KFileItem &item) const
{
    if (!item.isLocalFile()) {
        return {};
    }
    const int count = m_counter->count(item.localPath(), showHidden());
    return count < 0 ? QString() : countLabel(count);
}

QVariant FolderModel::data(const QModelIndex &index, int role) const
{
    if (role < NameRole || !index.isValid()) {
        return KDirSortFilterProxyModel::data(index, role);
    }
    const KFileItem item = itemAt(index.row());
    if (item.isNull()) {
        return {};
    }
    switch (role) {
    case NameRole:
        return item.text();
    case UrlRole:
        return item.url();
    case IsDirRole:
        return item.isDir();
    case IsHiddenRole:
        return item.isHidden();
    case IsLinkRole:
        return item.isLink();
    case GlyphRole:
    case TintRole:
    case KindLabelRole: {
        const Kind kind = kindOf(item.text(), item.currentMimeType().name(), item.isDir());
        return role == GlyphRole ? kind.glyph : role == TintRole ? kind.tint : kind.label;
    }
    case IconNameRole:
        return item.iconName();
    case SubtitleRole:
        return subtitle(item);
    case SizeTextRole:
        return item.isDir() ? countText(item) : formatSize(qint64(item.size()));
    case ModifiedTextRole: {
        const QDateTime time = item.time(KFileItem::ModificationTime);
        return time.isValid() ? formatDate(time) : QString();
    }
    case SelectedRole:
        return m_selection.isSelected(index);
    case PreviewableRole:
        return previewable(item);
    case PreviewKeyRole:
        // "<mtime>/<url codificada>": a fonte "image://thumb/" + previewKey muda quando o
        // arquivo muda, e a QML refaz a miniatura em vez de usar a do cache dela.
        // QString(...) explícito: com QT_USE_QSTRINGBUILDER (ligado pelo ECM), a soma é um
        // QStringBuilder, que não vira QVariant sozinho.
        return QString(QString::number(item.time(KFileItem::ModificationTime).toSecsSinceEpoch())
                       + QLatin1Char('/') + QString::fromLatin1(QUrl::toPercentEncoding(item.url().toString())));
    case VcsRole:
        return isSearch() ? QString() : m_git->stateOf(item.name());
    }
    return {};
}

bool FolderModel::filterAcceptsRow(int sourceRow, const QModelIndex &sourceParent) const
{
    if (m_query.trimmed().isEmpty()) {
        return true;
    }
    const KFileItem item = m_dirModel->itemForIndex(m_dirModel->index(sourceRow, 0, sourceParent));
    return matches(item.text(), m_query);
}

KFileItem FolderModel::itemAt(int row) const
{
    if (row < 0 || row >= rowCount()) {
        return {};
    }
    return m_dirModel->itemForIndex(mapToSource(index(row, 0)));
}

void FolderModel::selectWhenListed(const QUrl &url, bool rename)
{
    m_pendingUrl = url;
    m_pendingRename = rename;
    checkPending();
}

void FolderModel::showItems(const QList<QUrl> &items)
{
    const bool listed = std::all_of(items.cbegin(), items.cend(), [this](const QUrl &url) {
        return rowForUrl(url) >= 0;
    });
    if (listed && !m_loading) {
        selectUrls(items);
        m_restoreSelection.clear();
    } else {
        m_restoreSelection = items; // aplicada no fim da listagem
    }
}

void FolderModel::checkPending()
{
    if (m_pendingUrl.isEmpty()) {
        return;
    }
    const int row = rowForUrl(m_pendingUrl);
    if (row < 0) {
        return;
    }
    const bool rename = m_pendingRename;
    selectUrls({m_pendingUrl});
    m_pendingUrl.clear();
    if (rename) {
        Q_EMIT renameRequested(row);
    }
}

int FolderModel::rowForUrl(const QUrl &url) const
{
    const QModelIndex source = m_dirModel->indexForUrl(url);
    const QModelIndex proxy = mapFromSource(source);
    return proxy.isValid() ? proxy.row() : -1;
}

// --- Navegação -----------------------------------------------------------------------

void FolderModel::setUrl(const QUrl &url)
{
    go(url, true);
}

void FolderModel::go(const QUrl &target, bool remember)
{
    const QUrl url = target.adjusted(QUrl::StripTrailingSlash | QUrl::NormalizePathSegments);
    if (url == m_url && !m_url.isEmpty()) {
        return;
    }
    if (remember && !m_url.isEmpty()) {
        m_back.append(m_url);
        m_forward.clear();
    }
    // Voltar para a pasta de antes seleciona a subpasta de onde se veio, como no Dolphin.
    m_restoreSelection.clear();
    if (!m_url.isEmpty() && m_url.adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash) == url) {
        m_restoreSelection = {m_url};
    }
    m_url = url;
    m_pendingUrl.clear();
    m_query.clear();
    m_error.clear();
    m_anchor = QPersistentModelIndex();
    m_selection.clear();
    m_counter->clear();
    beginFilterChange();
    endFilterChange(Direction::Rows);
    m_dirModel->openUrl(url);
    m_git->setFolder(url.isLocalFile() ? url.toLocalFile() : QString());
    Q_EMIT urlChanged();
    Q_EMIT viewChanged();
    Q_EMIT selectionChanged();
}

bool FolderModel::canUp() const
{
    if (isSearch()) {
        return true; // subir sai da busca, de volta à pasta onde ela começou
    }
    return !KIO::upUrl(m_url).isEmpty() && KIO::upUrl(m_url) != m_url && !(isTrash() && m_url.path().length() <= 1);
}

void FolderModel::back()
{
    if (!m_back.isEmpty()) {
        m_forward.append(m_url);
        go(m_back.takeLast(), false);
    }
}

void FolderModel::forward()
{
    if (!m_forward.isEmpty()) {
        m_back.append(m_url);
        go(m_forward.takeLast(), false);
    }
}

void FolderModel::up()
{
    if (isSearch()) {
        go(searchRoot(), true);
    } else if (canUp()) {
        go(KIO::upUrl(m_url), true);
    }
}

void FolderModel::goHome()
{
    go(QUrl::fromLocalFile(QDir::homePath()), true);
}

void FolderModel::reload()
{
    m_counter->clear();
    m_git->refresh();
    m_dirModel->dirLister()->updateDirectory(m_url);
}

void FolderModel::activate(int row)
{
    const KFileItem item = itemAt(row);
    if (item.isNull()) {
        return;
    }
    if (item.isDir()) {
        go(item.targetUrl(), true);
    } else if (!isTrash()) {
        Q_EMIT openRequested(item);
    }
}

QString FolderModel::title() const
{
    if (m_placeLabel) {
        const QString label = m_placeLabel(m_url);
        if (!label.isEmpty()) {
            return label;
        }
    }
    if (isTrash() && m_url.path().length() <= 1) {
        return QStringLiteral("Lixeira");
    }
    if (isSearch()) {
        return QStringLiteral("Busca: “%1”").arg(searchText());
    }
    const QString name = m_url.fileName();
    return name.isEmpty() ? m_url.toDisplayString(QUrl::PreferLocalFile) : name;
}

QString FolderModel::location() const
{
    return (isSearch() ? searchRoot() : m_url).toDisplayString(QUrl::PreferLocalFile);
}

QString FolderModel::shortLocation() const
{
    const QUrl url = searchRoot();
    return url.isLocalFile() ? shortPath(url.toLocalFile()) : url.toDisplayString();
}

QString FolderModel::searchText() const
{
    return isSearch() ? QUrlQuery(m_url).queryItemValue(QStringLiteral("search"), QUrl::FullyDecoded) : QString();
}

bool FolderModel::searchContent() const
{
    return isSearch() && QUrlQuery(m_url).queryItemValue(QStringLiteral("checkContent")) == QLatin1String("yes");
}

QUrl FolderModel::searchRoot() const
{
    if (!isSearch()) {
        return m_url;
    }
    return QUrl(QUrlQuery(m_url).queryItemValue(QStringLiteral("url"), QUrl::FullyDecoded));
}

QVariantList FolderModel::crumbs() const
{
    QVariantList chain;
    QUrl url = searchRoot();
    // Sobe até um local conhecido (Pasta Pessoal, Documentos, um pendrive...) ou até a raiz.
    for (int guard = 0; guard < 256 && url.isValid(); ++guard) {
        const QString label = m_placeLabel ? m_placeLabel(url) : QString();
        const bool root = isRoot(url) || (url.scheme() == QLatin1String("trash") && url.path().length() <= 1);
        const bool place = !label.isEmpty() || root;
        chain.prepend(QVariantMap{
            {QStringLiteral("label"), !label.isEmpty() ? label : root ? rootLabel(url) : url.fileName()},
            {QStringLiteral("url"), url},
            {QStringLiteral("place"), place},
            {QStringLiteral("glyph"), place ? crumbGlyph(url) : QStringLiteral("folder")},
        });
        if (place) {
            break;
        }
        url = KIO::upUrl(url).adjusted(QUrl::StripTrailingSlash);
    }
    if (isSearch()) {
        chain.append(QVariantMap{{QStringLiteral("label"), title()}, {QStringLiteral("url"), m_url}, {QStringLiteral("place"), false}});
    }
    return chain;
}

void FolderModel::openLocation(const QString &text)
{
    QString input = text.trimmed();
    if (input.isEmpty()) {
        return;
    }
    if (input == QLatin1String("~") || input.startsWith(QLatin1String("~/"))) {
        input = QDir::homePath() + input.mid(1);
    }
    const QString base = searchRoot().isLocalFile() ? searchRoot().toLocalFile() : QDir::homePath();
    const QUrl url = QUrl::fromUserInput(input, base, QUrl::AssumeLocalFile);
    if (url.isLocalFile() && QFileInfo(url.toLocalFile()).isFile()) {
        go(url.adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash), true);
        selectWhenListed(url, false);
        return;
    }
    go(url, true);
}

void FolderModel::search(const QString &text, bool content)
{
    const QUrl root = searchRoot();
    if (text.trimmed().isEmpty()) {
        if (isSearch()) {
            go(root, true);
        }
        return;
    }
    QUrlQuery query;
    query.addQueryItem(QStringLiteral("search"), text.trimmed());
    if (content) {
        query.addQueryItem(QStringLiteral("checkContent"), QStringLiteral("yes"));
    }
    // O worker filenamesearch (e searchRoot) lê o valor com FullyDecoded. Codificado uma vez
    // só, um "%23" de uma pasta "x#y" viraria "#" e a pasta passaria a ser "x" (o resto, um
    // fragmento): a busca correria na pasta vizinha. Codificado duas vezes, volta a URL exata.
    query.addQueryItem(QStringLiteral("url"), QString::fromLatin1(QUrl::toPercentEncoding(root.toString(QUrl::FullyEncoded))));
    QUrl url(QStringLiteral("filenamesearch:"));
    url.setQuery(query);
    // Refinar uma busca não enche o histórico: só a entrada nela conta.
    go(url, !isSearch());
}

// --- Exibição ------------------------------------------------------------------------

void FolderModel::setQuery(const QString &query)
{
    if (query == m_query) {
        return;
    }
    beginFilterChange();
    m_query = query;
    endFilterChange(Direction::Rows);
    Q_EMIT viewChanged();
    Q_EMIT countChanged();
    Q_EMIT selectionChanged();
}

QString FolderModel::sortKey() const
{
    switch (sortColumn()) {
    case KDirModel::Size:
        return QStringLiteral("size");
    case KDirModel::ModifiedTime:
        return QStringLiteral("modified");
    case KDirModel::Type:
        return QStringLiteral("kind");
    default:
        return QStringLiteral("name");
    }
}

void FolderModel::setSort(const QString &key)
{
    static const QHash<QString, int> columns{
        {QStringLiteral("name"), KDirModel::Name},
        {QStringLiteral("size"), KDirModel::Size},
        {QStringLiteral("modified"), KDirModel::ModifiedTime},
        {QStringLiteral("kind"), KDirModel::Type},
    };
    const auto column = columns.constFind(key);
    if (column == columns.constEnd()) {
        qWarning("Vitral: ordenação desconhecida %s", qPrintable(key));
        return;
    }
    // Mesma chave inverte a ordem; outra chave volta à ordem crescente.
    const Qt::SortOrder order = (*column == sortColumn() && sortOrder() == Qt::AscendingOrder) ? Qt::DescendingOrder : Qt::AscendingOrder;
    sort(*column, order);
    Q_EMIT viewChanged();
}

bool FolderModel::showHidden() const
{
    return m_dirModel->dirLister()->showHiddenFiles();
}

void FolderModel::setShowHidden(bool show)
{
    if (show == showHidden()) {
        return;
    }
    KDirLister *lister = m_dirModel->dirLister();
    lister->setShowHiddenFiles(show);
    lister->emitChanges();
    m_counter->clear();
    Q_EMIT viewChanged();
}

void FolderModel::onCounted(const QString &path)
{
    const int row = rowForUrl(QUrl::fromLocalFile(path));
    if (row >= 0) {
        const QModelIndex changed = index(row, 0);
        Q_EMIT dataChanged(changed, changed, {SubtitleRole, SizeTextRole});
    }
}

// --- Seleção -------------------------------------------------------------------------

void FolderModel::onSelection(const QItemSelection &selected, const QItemSelection &deselected)
{
    for (const QItemSelection &part : {selected, deselected}) {
        for (const QItemSelectionRange &range : part) {
            Q_EMIT dataChanged(index(range.top(), 0), index(range.bottom(), 0), {SelectedRole});
        }
    }
    Q_EMIT selectionChanged();
}

void FolderModel::select(int row, const QString &how)
{
    if (row < 0 || row >= rowCount()) {
        clearSelection();
        return;
    }
    const QModelIndex target = index(row, 0);
    if (how == QLatin1String("toggle")) {
        m_selection.select(target, QItemSelectionModel::Toggle);
        m_anchor = target;
    } else if ((how == QLatin1String("range") || how == QLatin1String("extend")) && m_anchor.isValid()) {
        const int low = qMin(m_anchor.row(), row);
        const int high = qMax(m_anchor.row(), row);
        const QItemSelection range(index(low, 0), index(high, 0));
        // Shift+clique soma ao que já estava; Shift+setas define o intervalo a partir da âncora.
        m_selection.select(range, how == QLatin1String("range") ? QItemSelectionModel::Select : QItemSelectionModel::ClearAndSelect);
    } else {
        m_selection.select(target, QItemSelectionModel::ClearAndSelect);
        m_anchor = target;
    }
    m_selection.setCurrentIndex(target, QItemSelectionModel::NoUpdate);
}

void FolderModel::selectUrls(const QList<QUrl> &urls)
{
    QItemSelection selection;
    int first = -1;
    for (const QUrl &url : urls) {
        const int row = rowForUrl(url);
        if (row >= 0) {
            selection.select(index(row, 0), index(row, 0));
            first = first < 0 ? row : qMin(first, row);
        }
    }
    m_selection.select(selection, QItemSelectionModel::ClearAndSelect);
    if (first >= 0) {
        m_anchor = index(first, 0);
        m_selection.setCurrentIndex(index(first, 0), QItemSelectionModel::NoUpdate);
        Q_EMIT revealRequested(first);
    }
}

void FolderModel::selectRows(const QList<int> &rows, bool add)
{
    QItemSelection selection;
    for (int row : rows) {
        if (row >= 0 && row < rowCount()) {
            selection.select(index(row, 0), index(row, 0));
        }
    }
    m_selection.select(selection, add ? QItemSelectionModel::Select : QItemSelectionModel::ClearAndSelect);
}

QList<int> FolderModel::selectedRows() const
{
    QList<int> rows;
    for (const QModelIndex &chosen : m_selection.selectedIndexes()) {
        rows.append(chosen.row());
    }
    std::sort(rows.begin(), rows.end());
    return rows;
}

QString FolderModel::branch() const
{
    return m_git->branch();
}

bool FolderModel::isDirAt(int row) const
{
    const KFileItem item = itemAt(row);
    return !item.isNull() && item.isDir();
}

void FolderModel::selectAll()
{
    if (rowCount() > 0) {
        m_selection.select(QItemSelection(index(0, 0), index(rowCount() - 1, 0)), QItemSelectionModel::ClearAndSelect);
    }
}

void FolderModel::clearSelection()
{
    m_selection.clearSelection();
    m_anchor = QPersistentModelIndex();
}

void FolderModel::invertSelection()
{
    if (rowCount() > 0) {
        m_selection.select(QItemSelection(index(0, 0), index(rowCount() - 1, 0)), QItemSelectionModel::Toggle);
    }
}

int FolderModel::selectedCount() const
{
    return int(m_selection.selectedIndexes().size());
}

int FolderModel::currentRow() const
{
    const QModelIndex current = m_selection.currentIndex();
    if (current.isValid() && m_selection.isSelected(current)) {
        return current.row();
    }
    const QModelIndexList chosen = m_selection.selectedIndexes();
    if (chosen.isEmpty()) {
        return -1;
    }
    int first = chosen.first().row();
    for (const QModelIndex &index : chosen) {
        first = qMin(first, index.row());
    }
    return first;
}

KFileItemList FolderModel::selectedItems() const
{
    QModelIndexList chosen = m_selection.selectedIndexes();
    std::sort(chosen.begin(), chosen.end(), [](const QModelIndex &a, const QModelIndex &b) {
        return a.row() < b.row();
    });
    KFileItemList items;
    for (const QModelIndex &index : chosen) {
        items.append(m_dirModel->itemForIndex(mapToSource(index)));
    }
    return items;
}

QList<QUrl> FolderModel::selectedUrls() const
{
    return selectedItems().urlList();
}

QString FolderModel::nameAt(int row) const
{
    const KFileItem item = itemAt(row);
    return item.isNull() ? QString() : item.text();
}

QUrl FolderModel::urlAt(int row) const
{
    const KFileItem item = itemAt(row);
    return item.isNull() ? QUrl() : item.url();
}

int FolderModel::findPrefix(const QString &prefix, int from) const
{
    const QString wanted = fold(prefix);
    const int total = rowCount();
    for (int step = 0; step < total; ++step) {
        const int row = (qMax(from, 0) + step) % total;
        if (fold(nameAt(row)).startsWith(wanted)) {
            return row;
        }
    }
    return -1;
}

// --- Textos --------------------------------------------------------------------------

QString FolderModel::statusText() const
{
    const QString total = countLabel(rowCount());
    const KFileItemList chosen = selectedItems();
    if (chosen.isEmpty()) {
        return total;
    }
    qint64 size = 0;
    for (const KFileItem &item : chosen) {
        if (!item.isDir()) {
            size += qint64(item.size());
        }
    }
    QString text = total + QStringLiteral(" · ") + countLabel(chosen.size(), QStringLiteral("selecionado"), QStringLiteral("selecionados"));
    if (size > 0) {
        text += QStringLiteral(", ") + formatSize(size);
    }
    return text;
}

QVariantMap FolderModel::details() const
{
    const KFileItemList chosen = selectedItems();
    // Uma linha [rótulo, valor] como um item só: QVariantList::append(QVariantList) juntaria
    // os dois na lista de linhas, em vez de acrescentar a linha.
    auto row = [](const QString &label, const QString &value) {
        return QVariant(QVariantList{label, value});
    };
    if (chosen.size() == 1) {
        const KFileItem &item = chosen.first();
        const Kind kind = kindOf(item.text(), item.currentMimeType().name(), item.isDir());
        QVariantList rows{row(QStringLiteral("Tipo"), item.isDir() ? kind.label : item.mimeComment())};
        const QString size = item.isDir() ? countText(item) : formatSize(qint64(item.size()));
        if (!size.isEmpty() && !isTrash()) {
            rows.append(row(item.isDir() ? QStringLiteral("Conteúdo") : QStringLiteral("Tamanho"), size));
        }
        if (isTrash()) {
            const QString original = item.entry().stringValue(KIO::UDSEntry::UDS_EXTRA);
            if (!original.isEmpty()) {
                rows.append(row(QStringLiteral("Local original"), original));
            }
            const QString deleted = item.entry().stringValue(KIO::UDSEntry::UDS_EXTRA + 1);
            const QDateTime when = QDateTime::fromString(deleted, Qt::ISODate);
            if (when.isValid()) {
                rows.append(row(QStringLiteral("Apagado"), formatDate(when)));
            }
        }
        const QDateTime modified = item.time(KFileItem::ModificationTime);
        if (modified.isValid()) {
            rows.append(row(QStringLiteral("Modificado"), formatDate(modified)));
        }
        if (item.isLink()) {
            rows.append(row(QStringLiteral("Aponta para"), item.linkDest()));
        }
        if (!isTrash()) {
            rows.append(row(QStringLiteral("Local"), shortPath(item.url().adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash).toDisplayString(QUrl::PreferLocalFile))));
        }
        rows.append(row(QStringLiteral("Permissões"), item.permissionsString()));
        return {
            {QStringLiteral("title"), item.text()},
            {QStringLiteral("subtitle"), QString()},
            {QStringLiteral("glyph"), kind.glyph},
            {QStringLiteral("tint"), kind.tint},
            {QStringLiteral("url"), item.url()},
            {QStringLiteral("previewable"), previewable(item)},
            {QStringLiteral("previewKey"), data(index(currentRow(), 0), PreviewKeyRole)},
            {QStringLiteral("textual"), !item.isDir() && item.currentMimeType().inherits(QStringLiteral("text/plain"))},
            {QStringLiteral("kind"), item.isDir() ? kind.label : item.mimeComment()},
            {QStringLiteral("rows"), rows},
            {QStringLiteral("hint"), false},
        };
    }
    if (!chosen.isEmpty()) {
        qint64 size = 0;
        int folders = 0;
        for (const KFileItem &item : chosen) {
            item.isDir() ? ++folders : size += qint64(item.size());
        }
        QVariantList rows;
        if (folders > 0) {
            rows.append(row(QStringLiteral("Pastas"), QString::number(folders)));
        }
        if (chosen.size() - folders > 0) {
            rows.append(row(QStringLiteral("Arquivos"), QStringLiteral("%1 (%2)").arg(chosen.size() - folders).arg(formatSize(size))));
        }
        return {
            {QStringLiteral("title"), countLabel(chosen.size(), QStringLiteral("item selecionado"), QStringLiteral("itens selecionados"))},
            {QStringLiteral("subtitle"), QString()},
            {QStringLiteral("glyph"), QStringLiteral("file")},
            {QStringLiteral("tint"), QStringLiteral("color.text.secondary")},
            {QStringLiteral("rows"), rows},
            {QStringLiteral("hint"), false},
        };
    }
    const bool trashRoot = isTrash();
    return {
        {QStringLiteral("title"), title()},
        {QStringLiteral("subtitle"), countLabel(rowCount(), QStringLiteral("item visível"), QStringLiteral("itens visíveis"))},
        {QStringLiteral("glyph"), trashRoot ? QStringLiteral("trash") : QStringLiteral("folder")},
        {QStringLiteral("tint"), trashRoot ? QStringLiteral("color.text.secondary") : QStringLiteral("color.tint.cyan")},
        {QStringLiteral("rows"), QVariantList{}},
        {QStringLiteral("hint"), true},
    };
}
