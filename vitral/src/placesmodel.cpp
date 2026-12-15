#include "placesmodel.h"

#include <QFileInfo>

#include "dircounter.h"

#include <KCoreDirLister>
#include <KFilePlacesModel>

#include <QDir>

PlacesModel::PlacesModel(QObject *parent)
    : QSortFilterProxyModel(parent)
    , m_places(new KFilePlacesModel(this))
    , m_counter(new DirCounter(this))
    , m_trash(new KCoreDirLister(this))
{
    setSourceModel(m_places);
    connect(m_counter, &DirCounter::counted, this, [this](const QString &path) {
        for (int row = 0; row < rowCount(); ++row) {
            if (data(index(row, 0), UrlRole).toUrl().toLocalFile() == path) {
                Q_EMIT dataChanged(index(row, 0), index(row, 0), {CountRole});
            }
        }
    });
    connect(m_places, &KFilePlacesModel::setupDone, this, [this](const QModelIndex &source, bool success) {
        if (success) {
            Q_EMIT ready(m_places->url(source));
        }
    });
    connect(m_places, &KFilePlacesModel::errorMessage, this, [this](const QString &text) {
        Q_EMIT message(text, true);
    });
    // A lixeira: o worker trash: avisa quando muda (KDirNotify), e o lister reflete.
    m_trash->setAutoErrorHandlingEnabled(false);
    m_trash->setShowHiddenFiles(true);
    for (auto signal : {&KCoreDirLister::completed, &KCoreDirLister::clear}) {
        connect(m_trash, signal, this, &PlacesModel::countTrash);
    }
    connect(m_trash, &KCoreDirLister::itemsAdded, this, &PlacesModel::countTrash);
    connect(m_trash, &KCoreDirLister::itemsDeleted, this, &PlacesModel::countTrash);
    m_trash->openUrl(QUrl(QStringLiteral("trash:/")));
}

void PlacesModel::countTrash()
{
    const int count = int(m_trash->items().size());
    if (count != m_trashCount) {
        m_trashCount = count;
        Q_EMIT trashChanged();
    }
}

QHash<int, QByteArray> PlacesModel::roleNames() const
{
    return {
        {LabelRole, "label"},
        {UrlRole, "url"},
        {GlyphRole, "glyph"},
        {TintRole, "tint"},
        {CountRole, "count"},
        {SectionRole, "section"},
        {SetupNeededRole, "setupNeeded"},
        {EjectableRole, "ejectable"},
    };
}

bool PlacesModel::filterAcceptsRow(int sourceRow, const QModelIndex &sourceParent) const
{
    const QModelIndex source = m_places->index(sourceRow, 0, sourceParent);
    if (m_places->isHidden(source) || m_places->isGroupHidden(source)) {
        return false;
    }
    // A lixeira vai para o rodapé; as buscas salvas e "recentes" ficam fora da barra por ora.
    const QString scheme = m_places->url(source).scheme();
    return scheme != QLatin1String("trash") && scheme != QLatin1String("timeline") && scheme != QLatin1String("baloosearch")
        && scheme != QLatin1String("recentlyused");
}

QString PlacesModel::glyphFor(const QString &icon)
{
    static const QHash<QString, QString> glyphs{
        {QStringLiteral("user-home"), QStringLiteral("home")},
        {QStringLiteral("folder-home"), QStringLiteral("home")},
        {QStringLiteral("user-desktop"), QStringLiteral("desktop")},
        {QStringLiteral("folder-desktop"), QStringLiteral("desktop")},
        {QStringLiteral("folder-documents"), QStringLiteral("documents")},
        {QStringLiteral("folder-download"), QStringLiteral("download")},
        {QStringLiteral("folder-downloads"), QStringLiteral("download")},
        {QStringLiteral("folder-pictures"), QStringLiteral("pictures")},
        {QStringLiteral("folder-images"), QStringLiteral("pictures")},
        {QStringLiteral("folder-music"), QStringLiteral("music")},
        {QStringLiteral("folder-videos"), QStringLiteral("videos")},
        {QStringLiteral("folder-templates"), QStringLiteral("templates")},
        {QStringLiteral("folder-publicshare"), QStringLiteral("public")},
        {QStringLiteral("folder-development"), QStringLiteral("code")},
        {QStringLiteral("folder-code"), QStringLiteral("code")},
        {QStringLiteral("folder-network"), QStringLiteral("network")},
        {QStringLiteral("folder-remote"), QStringLiteral("network")},
        {QStringLiteral("network-workgroup"), QStringLiteral("network")},
        {QStringLiteral("user-trash"), QStringLiteral("trash")},
        {QStringLiteral("document-open-recent"), QStringLiteral("recent")},
        {QStringLiteral("folder-open-recent"), QStringLiteral("recent")},
        {QStringLiteral("folder-root"), QStringLiteral("drive")},
    };
    const auto found = glyphs.constFind(icon);
    if (found != glyphs.constEnd()) {
        return *found;
    }
    if (icon.startsWith(QLatin1String("drive-")) || icon.startsWith(QLatin1String("media-"))) {
        return QStringLiteral("drive");
    }
    return QStringLiteral("folder");
}

QString PlacesModel::tintFor(const QString &glyph)
{
    static const QHash<QString, QString> tints{
        {QStringLiteral("home"), QStringLiteral("color.tint.cyan")},
        {QStringLiteral("desktop"), QStringLiteral("color.tint.violet")},
        {QStringLiteral("documents"), QStringLiteral("color.tint.orange")},
        {QStringLiteral("code"), QStringLiteral("color.tint.green")},
        {QStringLiteral("pictures"), QStringLiteral("color.tint.pink")},
        {QStringLiteral("music"), QStringLiteral("color.tint.green")},
        {QStringLiteral("videos"), QStringLiteral("color.tint.red")},
        {QStringLiteral("templates"), QStringLiteral("color.tint.yellow")},
        {QStringLiteral("public"), QStringLiteral("color.tint.green")},
        {QStringLiteral("network"), QStringLiteral("color.tint.cyan")},
        {QStringLiteral("recent"), QStringLiteral("color.tint.violet")},
        {QStringLiteral("folder"), QStringLiteral("color.tint.cyan")},
    };
    return tints.value(glyph, QStringLiteral("color.text.secondary"));
}

QVariant PlacesModel::data(const QModelIndex &index, int role) const
{
    if (role < LabelRole) {
        return QSortFilterProxyModel::data(index, role);
    }
    const QModelIndex source = mapToSource(index);
    const QUrl url = m_places->url(source);
    switch (role) {
    case LabelRole: {
        // "Pessoal" no KDE; a referência usa "Pasta Pessoal".
        if (url.isLocalFile() && QDir(url.toLocalFile()) == QDir::home()) {
            return QStringLiteral("Pasta Pessoal");
        }
        return m_places->text(source);
    }
    case UrlRole:
        return url;
    case GlyphRole:
        return glyphFor(source.data(KFilePlacesModel::IconNameRole).toString());
    case TintRole:
        return tintFor(data(index, GlyphRole).toString());
    case CountRole: {
        if (!url.isLocalFile() || m_places->isDevice(source)) {
            return QString();
        }
        const int count = m_counter->count(url.toLocalFile(), false);
        return count < 0 ? QString() : QString::number(count);
    }
    case SectionRole:
        switch (m_places->groupType(source)) {
        case KFilePlacesModel::RemoteType:
            return QStringLiteral("Rede");
        case KFilePlacesModel::DevicesType:
        case KFilePlacesModel::RemovableDevicesType:
            return QStringLiteral("Dispositivos");
        default:
            return QStringLiteral("Locais");
        }
    case SetupNeededRole:
        return m_places->setupNeeded(source);
    case EjectableRole:
        return m_places->isDevice(source) && (source.data(KFilePlacesModel::TeardownAllowedRole).toBool() || source.data(KFilePlacesModel::EjectAllowedRole).toBool());
    }
    return {};
}

QString PlacesModel::labelFor(const QUrl &url) const
{
    const QUrl wanted = url.adjusted(QUrl::StripTrailingSlash);
    for (int row = 0; row < rowCount(); ++row) {
        if (data(index(row, 0), UrlRole).toUrl().adjusted(QUrl::StripTrailingSlash) == wanted) {
            return data(index(row, 0), LabelRole).toString();
        }
    }
    return {};
}

void PlacesModel::activate(int row)
{
    const QModelIndex source = mapToSource(index(row, 0));
    if (!source.isValid()) {
        return;
    }
    if (m_places->setupNeeded(source)) {
        m_places->requestSetup(source); // monta; `setupDone` emite `ready`
        return;
    }
    Q_EMIT ready(m_places->url(source));
}

void PlacesModel::eject(int row)
{
    const QModelIndex source = mapToSource(index(row, 0));
    if (!source.isValid()) {
        return;
    }
    if (source.data(KFilePlacesModel::EjectAllowedRole).toBool()) {
        m_places->requestEject(source);
    } else {
        m_places->requestTeardown(source);
    }
}

void PlacesModel::addPlace(const QUrl &url)
{
    if (url.isLocalFile() && !QFileInfo(url.toLocalFile()).isDir()) {
        Q_EMIT message(QStringLiteral("Só pastas podem entrar nos locais."), true);
        return;
    }
    if (!labelFor(url).isEmpty()) {
        Q_EMIT message(QStringLiteral("“%1” já está nos locais").arg(labelFor(url)), false);
        return;
    }
    m_places->addPlace(url.fileName().isEmpty() ? url.toDisplayString() : url.fileName(), url);
    Q_EMIT message(QStringLiteral("“%1” adicionado aos locais").arg(url.fileName()), false);
}

void PlacesModel::removePlace(int row)
{
    const QModelIndex source = mapToSource(index(row, 0));
    if (source.isValid() && !m_places->isDevice(source)) {
        m_places->removePlace(source);
    }
}
