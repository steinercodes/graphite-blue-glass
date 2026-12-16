#include "operations.h"

#include "foldermodel.h"
#include "text.h"

#include <KFileItemActions>
#include <KFileItemListProperties>
#include <KIO/ApplicationLauncherJob>
#include <KIO/CopyJob>
#include <KIO/DeleteJob>
#include <KIO/EmptyTrashJob>
#include <KIO/FileSystemFreeSpaceJob>
#include <KIO/FileUndoManager>
#include <KIO/JobUiDelegateFactory>
#include <KIO/BatchRenameJob>
#include <KIO/MkdirJob>
#include <KIO/OpenUrlJob>
#include <KIO/Paste>
#include <KIO/PasteJob>
#include <KIO/RestoreJob>
#include <KIO/StoredTransferJob>
#include <KPropertiesDialog>
#include <KTerminalLauncherJob>

#include <QClipboard>
#include <QCursor>
#include <QFileInfo>
#include <QFile>
#include <QStringDecoder>

#include <algorithm>
#include <memory>
#include <QGuiApplication>
#include <QMenu>
#include <QMimeData>
#include <QMimeDatabase>
#include <QSet>
#include <QWindow>

using namespace Vitral;

Operations::Operations(QObject *parent)
    : QObject(parent)
{
    connect(QGuiApplication::clipboard(), &QClipboard::dataChanged, this, &Operations::clipboardChanged);
    KIO::FileUndoManager *undo = KIO::FileUndoManager::self();
    connect(undo, &KIO::FileUndoManager::undoAvailable, this, &Operations::undoChanged);
    connect(undo, &KIO::FileUndoManager::undoTextChanged, this, &Operations::undoChanged);
    connect(undo, &KIO::FileUndoManager::undoJobFinished, this, [this] {
        Q_EMIT message(QStringLiteral("Desfeito"), false);
    });
}

bool Operations::canPaste() const
{
    const QMimeData *data = QGuiApplication::clipboard()->mimeData();
    return data && KIO::canPasteMimeData(data);
}

bool Operations::canUndo() const
{
    return KIO::FileUndoManager::self()->isUndoAvailable();
}

QString Operations::undoText() const
{
    return KIO::FileUndoManager::self()->undoText();
}

void Operations::watch(KJob *job, const QString &success)
{
    // Diálogos do KDE para conflitos ("já existe: substituir, pular, renomear") e erros.
    job->setUiDelegate(KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingEnabled, nullptr));
    connect(job, &KJob::result, this, [this, success](KJob *finished) {
        if (finished->error() == KIO::ERR_USER_CANCELED) {
            return;
        }
        if (finished->error()) {
            Q_EMIT message(finished->errorString(), true);
        } else if (!success.isEmpty()) {
            Q_EMIT message(success, false);
        }
    });
}

// --- Área de transferência -----------------------------------------------------------

void Operations::copy(const QList<QUrl> &urls)
{
    if (urls.isEmpty()) {
        return;
    }
    auto *data = new QMimeData;
    data->setUrls(urls);
    KIO::setClipboardDataCut(data, false);
    QGuiApplication::clipboard()->setMimeData(data);
    Q_EMIT message(countLabel(urls.size(), QStringLiteral("item copiado"), QStringLiteral("itens copiados")), false);
}

void Operations::cut(const QList<QUrl> &urls)
{
    if (urls.isEmpty()) {
        return;
    }
    auto *data = new QMimeData;
    data->setUrls(urls);
    KIO::setClipboardDataCut(data, true);
    QGuiApplication::clipboard()->setMimeData(data);
    Q_EMIT message(countLabel(urls.size(), QStringLiteral("item recortado"), QStringLiteral("itens recortados")), false);
}

void Operations::paste(const QUrl &folder)
{
    const QMimeData *data = QGuiApplication::clipboard()->mimeData();
    if (!data || !KIO::canPasteMimeData(data)) {
        return;
    }
    const bool cut = KIO::isClipboardDataCut(data);
    for (const QUrl &source : data->urls()) {
        if (cut && (source == folder || source.isParentOf(folder))) {
            Q_EMIT message(QStringLiteral("Não dá para mover “%1” para dentro de si mesmo.").arg(source.fileName()), true);
            return;
        }
    }
    // KIO::paste cuida de URLs, de texto e de imagens coladas, registra o desfazer e, num
    // recorte, limpa a área de transferência no fim.
    KIO::Job *job = KIO::paste(data, folder);
    watch(job);
}

void Operations::copyTo(const QList<QUrl> &urls, const QUrl &folder)
{
    if (urls.isEmpty()) {
        return;
    }
    KIO::CopyJob *job = KIO::copy(urls, folder);
    KIO::FileUndoManager::self()->recordCopyJob(job);
    watch(job);
}

void Operations::moveTo(const QList<QUrl> &urls, const QUrl &folder)
{
    for (const QUrl &source : urls) {
        if (source == folder || source.isParentOf(folder)) {
            Q_EMIT message(QStringLiteral("Não dá para mover “%1” para dentro de si mesmo.").arg(source.fileName()), true);
            return;
        }
    }
    if (urls.isEmpty()) {
        return;
    }
    KIO::CopyJob *job = KIO::move(urls, folder);
    KIO::FileUndoManager::self()->recordCopyJob(job);
    watch(job);
}

void Operations::linkTo(const QList<QUrl> &urls, const QUrl &folder)
{
    if (urls.isEmpty()) {
        return;
    }
    KIO::CopyJob *job = KIO::link(urls, folder);
    KIO::FileUndoManager::self()->recordCopyJob(job);
    watch(job);
}

QList<QUrl> Operations::dropSources(const QList<QUrl> &urls, const QUrl &folder)
{
    const QUrl target = folder.adjusted(QUrl::StripTrailingSlash);
    QList<QUrl> sources;
    for (const QUrl &url : urls) {
        const QUrl source = url.adjusted(QUrl::StripTrailingSlash);
        if (source != target && !source.isParentOf(target)) {
            sources.append(url);
        }
    }
    return sources;
}

void Operations::drop(const QList<QUrl> &dropped, const QUrl &folder)
{
    if (dropped.isEmpty() || !folder.isValid()) {
        return;
    }
    const QList<QUrl> urls = dropSources(dropped, folder);
    if (urls.size() < dropped.size()) {
        Q_EMIT message(QStringLiteral("Uma pasta não vai para dentro dela mesma: ficou de fora."), false);
        if (urls.isEmpty()) {
            return;
        }
    }
    // Tudo já está nesta pasta (soltou de volta onde estava): nada a fazer.
    const bool alreadyHere = std::all_of(urls.cbegin(), urls.cend(), [&folder](const QUrl &url) {
        return url.adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash) == folder.adjusted(QUrl::StripTrailingSlash);
    });
    if (alreadyHere) {
        return;
    }
    if (folder.scheme() == QLatin1String("trash")) {
        trash(urls);
        return;
    }
    const Qt::KeyboardModifiers modifiers = QGuiApplication::queryKeyboardModifiers();
    const bool shift = modifiers & Qt::ShiftModifier;
    const bool control = modifiers & Qt::ControlModifier;
    if (shift && control) {
        linkTo(urls, folder);
    } else if (shift) {
        moveTo(urls, folder);
    } else if (control) {
        copyTo(urls, folder);
    } else {
        auto *menu = new QMenu;
        auto add = [menu](const QString &text, const QString &shortcut, auto slot) {
            QAction *action = menu->addAction(text, slot);
            action->setShortcut(QKeySequence(shortcut));
        };
        add(QStringLiteral("Mover aqui"), QStringLiteral("Shift"), [this, urls, folder] { moveTo(urls, folder); });
        add(QStringLiteral("Copiar aqui"), QStringLiteral("Ctrl"), [this, urls, folder] { copyTo(urls, folder); });
        add(QStringLiteral("Vincular aqui"), QStringLiteral("Ctrl+Shift"), [this, urls, folder] { linkTo(urls, folder); });
        menu->addSeparator();
        add(QStringLiteral("Cancelar"), QStringLiteral("Esc"), [] {});
        popup(menu);
    }
}

// --- Lixeira -------------------------------------------------------------------------

void Operations::trash(const QList<QUrl> &urls)
{
    if (urls.isEmpty()) {
        return;
    }
    KIO::CopyJob *job = KIO::trash(urls);
    KIO::FileUndoManager::self()->recordJob(KIO::FileUndoManager::Trash, urls, QUrl(QStringLiteral("trash:/")), job);
    watch(job, countLabel(urls.size(), QStringLiteral("item movido para a lixeira"), QStringLiteral("itens movidos para a lixeira")));
}

void Operations::deletePermanently(const QList<QUrl> &urls)
{
    // A confirmação é feita pela interface antes (Shift+Del, "Excluir permanentemente").
    if (!urls.isEmpty()) {
        watch(KIO::del(urls), countLabel(urls.size(), QStringLiteral("item excluído"), QStringLiteral("itens excluídos")));
    }
}

void Operations::restore(const QList<QUrl> &urls)
{
    if (!urls.isEmpty()) {
        watch(KIO::restoreFromTrash(urls), countLabel(urls.size(), QStringLiteral("item restaurado"), QStringLiteral("itens restaurados")));
    }
}

void Operations::emptyTrash()
{
    watch(KIO::emptyTrash(), QStringLiteral("Lixeira esvaziada"));
}

// --- Criar e renomear ----------------------------------------------------------------

void Operations::create(const QUrl &folder, bool isFile)
{
    const QString base = isFile ? QStringLiteral("Novo arquivo.txt") : QStringLiteral("Nova pasta");
    QString name = base;
    if (folder.isLocalFile()) {
        const QString path = folder.toLocalFile();
        name = uniqueName(base, isFile, [&path](const QString &candidate) {
            const QFileInfo info(path + QLatin1Char('/') + candidate);
            return info.exists() || info.isSymLink();
        });
    }
    QUrl target = folder;
    target.setPath(folder.path() + (folder.path().endsWith(QLatin1Char('/')) ? QString() : QStringLiteral("/")) + name);
    KIO::Job *job = nullptr;
    if (isFile) {
        // Arquivo vazio, sem sobrescrever (sem a flag Overwrite o put recusa um existente).
        job = KIO::storedPut(QByteArray(), target, -1, KIO::HideProgressInfo);
        KIO::FileUndoManager::self()->recordJob(KIO::FileUndoManager::Put, {}, target, job);
    } else {
        job = KIO::mkdir(target);
        KIO::FileUndoManager::self()->recordJob(KIO::FileUndoManager::Mkdir, {}, target, job);
    }
    watch(job);
    connect(job, &KJob::result, this, [this, target](KJob *finished) {
        if (!finished->error()) {
            Q_EMIT created(target);
        }
    });
}

void Operations::newFolder(const QUrl &folder)
{
    create(folder, false);
}

void Operations::newFile(const QUrl &folder)
{
    create(folder, true);
}

void Operations::rename(const QUrl &url, const QString &name)
{
    const QString problem = nameProblem(name);
    if (!problem.isEmpty()) {
        Q_EMIT message(problem, true);
        return;
    }
    if (name == url.fileName()) {
        return;
    }
    QUrl destination = url.adjusted(QUrl::RemoveFilename);
    destination.setPath(destination.path() + name);
    if (destination.isLocalFile()) {
        const QFileInfo existing(destination.toLocalFile());
        // Só a caixa mudou ("foto" -> "Foto") num sistema que ignora a caixa: é o mesmo item.
        const bool sameItem = existing.exists() && QFileInfo(url.toLocalFile()).canonicalFilePath() == existing.canonicalFilePath()
            && url.fileName().compare(name, Qt::CaseInsensitive) == 0;
        if ((existing.exists() || existing.isSymLink()) && !sameItem) {
            Q_EMIT message(QStringLiteral("Já existe um item chamado “%1”.").arg(name), true);
            return;
        }
    }
    KIO::CopyJob *job = KIO::moveAs(url, destination, KIO::HideProgressInfo);
    KIO::FileUndoManager::self()->recordJob(KIO::FileUndoManager::Rename, {url}, destination, job);
    watch(job);
    connect(job, &KJob::result, this, [this, destination](KJob *finished) {
        if (!finished->error()) {
            Q_EMIT renamed(destination);
        }
    });
}

namespace
{
// Nome sem extensão e extensão (com o ponto), como o KIO separa ao renomear em lote: pastas
// não têm extensão; arquivos usam a extensão conhecida do tipo ("foto.tar.gz" -> ".tar.gz").
std::pair<QString, QString> splitName(const QUrl &url)
{
    const QString name = url.fileName();
    if (url.isLocalFile() && QFileInfo(url.toLocalFile()).isDir()) {
        return {name, QString()};
    }
    const QString suffix = QMimeDatabase().suffixForFileName(name);
    if (!suffix.isEmpty() && name.size() > suffix.size() + 1) {
        return {name.left(name.size() - suffix.size() - 1), name.right(suffix.size() + 1)};
    }
    const qsizetype dot = name.lastIndexOf(QLatin1Char('.'));
    if (dot > 0) {
        return {name.left(dot), name.mid(dot)};
    }
    return {name, QString()};
}
} // namespace

QVariantMap Operations::batchPreview(const QList<QUrl> &urls, const QString &mode, const QString &first, const QString &second, int start)
{
    QStringList names;
    QString error;
    QSet<QString> seen;
    QSet<QString> sources;
    for (const QUrl &url : urls) {
        sources.insert(url.toString());
    }
    for (int i = 0; i < urls.size(); ++i) {
        const auto [stem, extension] = splitName(urls.at(i));
        const QString name = renameStem(stem, i, mode, first, second, start) + extension;
        names.append(name);
        if (!error.isEmpty()) {
            continue;
        }
        const QString problem = nameProblem(name);
        if (!problem.isEmpty()) {
            error = QStringLiteral("“%1”: %2").arg(name, problem);
        } else if (seen.contains(name)) {
            error = QStringLiteral("Dois itens ficariam com o nome “%1”.").arg(name);
        } else {
            QUrl target = urls.at(i).adjusted(QUrl::RemoveFilename);
            target.setPath(target.path() + name);
            if (target != urls.at(i) && target.isLocalFile() && QFileInfo::exists(target.toLocalFile())) {
                // O KIO renomeia um item por vez, na ordem: um nome novo igual ao nome atual de
                // outro item da seleção (trocar nomes, renumerar a partir de 2) cai no diálogo
                // "já existe", e "Sobrescrever" apagaria esse outro item.
                error = sources.contains(target.toString())
                    ? QStringLiteral("“%1” é o nome atual de outro item da seleção. Renomeie em duas etapas, passando por outro nome.").arg(name)
                    : QStringLiteral("Já existe um item chamado “%1”.").arg(name);
            }
        }
        seen.insert(name);
    }
    return {{QStringLiteral("names"), names}, {QStringLiteral("error"), error}};
}

void Operations::batchRename(const QList<QUrl> &urls, const QString &mode, const QString &first, const QString &second, int start)
{
    if (urls.isEmpty()) {
        return;
    }
    const QString error = batchPreview(urls, mode, first, second, start).value(QStringLiteral("error")).toString();
    if (!error.isEmpty()) {
        Q_EMIT message(error, true);
        return;
    }
    // O KIO chama a função uma vez por item, na ordem da lista.
    auto position = std::make_shared<int>(0);
    KIO::BatchRenameJob *job = KIO::batchRenameWithFunction(
        urls,
        [position, mode, first, second, start](QStringView stem) {
            return renameStem(stem.toString(), (*position)++, mode, first, second, start);
        },
        KIO::HideProgressInfo);
    KIO::FileUndoManager::self()->recordJob(KIO::FileUndoManager::BatchRename, urls, QUrl(), job);
    watch(job, countLabel(urls.size(), QStringLiteral("item renomeado"), QStringLiteral("itens renomeados")));
}

void Operations::undo()
{
    if (canUndo()) {
        KIO::FileUndoManager::self()->undo();
    }
}

// --- Abrir ---------------------------------------------------------------------------

void Operations::open(const QUrl &url)
{
    auto *job = new KIO::OpenUrlJob(url);
    // Executáveis e scripts: pergunta antes de rodar, como o Dolphin.
    job->setShowOpenOrExecuteDialog(true);
    watch(job);
    job->start();
}

void Operations::openItem(const KFileItem &item)
{
    auto *job = new KIO::OpenUrlJob(item.targetUrl(), item.mimetype());
    job->setShowOpenOrExecuteDialog(true);
    watch(job);
    job->start();
}

void Operations::openWith(const QList<QUrl> &urls)
{
    // Sem aplicativo escolhido, o job mostra o diálogo "Abrir com" do KDE.
    auto *job = new KIO::ApplicationLauncherJob();
    job->setUrls(urls);
    watch(job);
    job->start();
}

void Operations::properties(const QList<QUrl> &urls)
{
    if (!urls.isEmpty()) {
        KPropertiesDialog::showDialog(urls, nullptr, false);
    }
}

void Operations::openTerminal(const QUrl &folder)
{
    auto *job = new KTerminalLauncherJob(QString());
    job->setWorkingDirectory(folder.isLocalFile() ? folder.toLocalFile() : QString());
    watch(job);
    job->start();
}

void Operations::copyLocation(const QList<QUrl> &urls)
{
    QStringList lines;
    for (const QUrl &url : urls) {
        lines.append(url.toDisplayString(QUrl::PreferLocalFile));
    }
    QGuiApplication::clipboard()->setText(lines.join(QLatin1Char('\n')));
    Q_EMIT message(QStringLiteral("Caminho copiado"), false);
}

QString Operations::readText(const QUrl &url, int limit)
{
    if (!url.isLocalFile()) {
        return {};
    }
    QFile file(url.toLocalFile());
    if (!file.open(QIODevice::ReadOnly)) {
        return {};
    }
    QByteArray data = file.read(limit);
    const bool truncated = !file.atEnd();
    if (truncated) {
        // Não corta um caractere de vários bytes ao meio: se o último ficou incompleto, sai.
        qsizetype lead = data.size() - 1;
        while (lead > 0 && (quint8(data.at(lead)) & 0xC0) == 0x80) {
            --lead;
        }
        const quint8 first = lead >= 0 ? quint8(data.at(lead)) : 0;
        const qsizetype length = first >= 0xF0 ? 4 : first >= 0xE0 ? 3 : first >= 0xC0 ? 2 : 1;
        if (lead >= 0 && data.size() - lead < length) {
            data.truncate(lead);
        }
    }
    // Sem estado: uma sequência incompleta no fim é erro, não "continua no próximo pedaço".
    QStringDecoder decoder(QStringDecoder::Utf8, QStringDecoder::Flag::Stateless);
    QString text = decoder.decode(data);
    if (decoder.hasError() || text.contains(QChar(0))) {
        return {}; // binário ou outra codificação
    }
    if (truncated) {
        text += QStringLiteral("\n…");
    }
    return text;
}

void Operations::updateSpace(const QUrl &folder)
{
    KIO::FileSystemFreeSpaceJob *job = KIO::fileSystemFreeSpace(folder);
    connect(job, &KJob::result, this, [this, job] {
        if (job->error() || job->size() == 0) {
            m_freeSpace.clear();
            m_usedFraction = 0.0;
        } else {
            m_freeSpace = formatSize(qint64(job->availableSize())) + QStringLiteral(" livres");
            m_usedFraction = 1.0 - double(job->availableSize()) / double(job->size());
        }
        Q_EMIT spaceChanged();
    });
}

// --- Menu de contexto ----------------------------------------------------------------

void Operations::popup(QMenu *menu)
{
    menu->setAttribute(Qt::WA_DeleteOnClose);
    menu->winId(); // cria a janela nativa para dar o pai (exigência do Wayland para popups)
    if (m_window && menu->windowHandle()) {
        menu->windowHandle()->setTransientParent(m_window);
    }
    menu->popup(QCursor::pos());
}

void Operations::contextMenu(FolderModel *model, int row)
{
    auto *menu = new QMenu;
    const QUrl folder = model->url();
    const bool inTrash = model->isTrash();
    // As ações rodam depois, com o menu aberto por quanto tempo for: a aba pode fechar (um pedido
    // D-Bus, Ctrl+W) e a lista pode mudar (um download, a ordenação). Por isso guardam um
    // QPointer e a URL do item, nunca a linha.
    const QPointer<FolderModel> guarded(model);
    const bool inSearch = model->isSearch();
    auto add = [menu](const QString &text, const QString &shortcut, auto slot, bool enabled = true) {
        QAction *action = menu->addAction(text, slot);
        if (!shortcut.isEmpty()) {
            action->setShortcut(QKeySequence(shortcut));
        }
        action->setEnabled(enabled);
        return action;
    };

    if (row < 0) {
        // Menu da pasta.
        if (!inTrash) {
            // Numa busca, a "pasta" é a lista de resultados (filenamesearch:): não recebe itens.
            add(QStringLiteral("Nova pasta"), QStringLiteral("Ctrl+Shift+N"), [this, folder] { newFolder(folder); }, !inSearch);
            add(QStringLiteral("Novo arquivo"), QString(), [this, folder] { newFile(folder); }, !inSearch);
            menu->addSeparator();
            add(QStringLiteral("Colar"), QStringLiteral("Ctrl+V"), [this, folder] { paste(folder); }, canPaste() && !inSearch);
        } else {
            add(QStringLiteral("Esvaziar a lixeira"), QString(), [this] { Q_EMIT emptyTrashRequested(); }, model->count() > 0);
        }
        add(QStringLiteral("Desfazer: ") + undoText(), QStringLiteral("Ctrl+Z"), [this] { undo(); }, canUndo());
        menu->addSeparator();
        add(QStringLiteral("Selecionar tudo"), QStringLiteral("Ctrl+A"), [guarded] {
            if (guarded) {
                guarded->selectAll();
            }
        });
        QAction *hidden = add(QStringLiteral("Mostrar ocultos"), QStringLiteral("Ctrl+H"), [guarded] {
            if (guarded) {
                guarded->toggleHidden();
            }
        });
        hidden->setCheckable(true);
        hidden->setChecked(model->showHidden());
        if (!inTrash) {
            menu->addSeparator();
            add(QStringLiteral("Abrir terminal aqui"), QStringLiteral("Alt+Shift+F4"), [this, folder] { openTerminal(folder); }, folder.isLocalFile());
            add(QStringLiteral("Copiar caminho"), QStringLiteral("Ctrl+Alt+C"), [this, folder] { copyLocation({folder}); });
            // Ações de serviço da própria pasta (por exemplo, "Compactar" do Ark não se aplica,
            // mas "Abrir com" e os plugins de pasta sim).
            auto *actions = new KFileItemActions(menu);
            actions->setItemListProperties(KFileItemListProperties(KFileItemList{KFileItem(folder)}));
            actions->addActionsTo(menu);
            menu->addSeparator();
            add(QStringLiteral("Propriedades"), QStringLiteral("Alt+Return"), [this, folder] { properties({folder}); });
        }
        popup(menu);
        return;
    }

    // Menu de itens: garante que o item clicado faz parte da seleção.
    if (!model->data(model->index(row, 0), FolderModel::SelectedRole).toBool()) {
        model->select(row, QStringLiteral("single"));
    }
    const KFileItemList items = model->selectedItems();
    const QList<QUrl> urls = items.urlList();
    const bool single = items.size() == 1;

    if (inTrash) {
        add(QStringLiteral("Restaurar"), QString(), [this, urls] { restore(urls); });
        add(QStringLiteral("Excluir permanentemente"), QStringLiteral("Shift+Del"), [this, urls] { Q_EMIT deleteRequested(urls); });
        menu->addSeparator();
        add(QStringLiteral("Propriedades"), QStringLiteral("Alt+Return"), [this, urls] { properties(urls); });
        popup(menu);
        return;
    }

    const QUrl clicked = single ? items.first().url() : QUrl();
    if (single && items.first().isDir()) {
        add(QStringLiteral("Abrir"), QStringLiteral("Return"), [guarded, clicked] {
            const int current = guarded ? guarded->rowForUrl(clicked) : -1;
            if (current >= 0) {
                guarded->activate(current);
            }
        });
        add(QStringLiteral("Abrir em nova aba"), QStringLiteral("Ctrl+Return"), [this, items] { Q_EMIT newTabRequested(items.first().targetUrl()); });
    } else if (single) {
        add(QStringLiteral("Abrir"), QStringLiteral("Return"), [this, items] { openItem(items.first()); });
    }
    // "Abrir com" (aplicativos associados ao tipo) e ações de serviço de outros apps
    // (compactar/extrair com o Ark, enviar, editar como root etc.).
    auto *actions = new KFileItemActions(menu);
    actions->setItemListProperties(KFileItemListProperties(items));
    connect(actions, &KFileItemActions::error, this, [this](const QString &text) {
        Q_EMIT message(text, true);
    });
    actions->insertOpenWithActionsTo(nullptr, menu, {});
    menu->addSeparator();
    add(QStringLiteral("Recortar"), QStringLiteral("Ctrl+X"), [this, urls] { cut(urls); });
    add(QStringLiteral("Copiar"), QStringLiteral("Ctrl+C"), [this, urls] { copy(urls); });
    add(QStringLiteral("Copiar caminho"), QStringLiteral("Ctrl+Alt+C"), [this, urls] { copyLocation(urls); });
    if (single && items.first().isDir()) {
        add(QStringLiteral("Colar dentro"), QString(), [this, items] { paste(items.first().targetUrl()); }, canPaste());
    }
    menu->addSeparator();
    add(
        QStringLiteral("Renomear"),
        QStringLiteral("F2"),
        [this, guarded, clicked] {
            const int current = guarded ? guarded->rowForUrl(clicked) : -1;
            if (current >= 0) {
                Q_EMIT renameRequested(current);
            }
        },
        single);
    add(QStringLiteral("Mover para a lixeira"), QStringLiteral("Del"), [this, urls] { trash(urls); });
    add(QStringLiteral("Excluir permanentemente"), QStringLiteral("Shift+Del"), [this, urls] { Q_EMIT deleteRequested(urls); });
    menu->addSeparator();
    actions->addActionsTo(menu);
    if (single && items.first().isDir() && items.first().isLocalFile()) {
        const QUrl target = items.first().targetUrl();
        add(QStringLiteral("Abrir terminal aqui"), QString(), [this, target] { openTerminal(target); });
    }
    menu->addSeparator();
    add(QStringLiteral("Propriedades"), QStringLiteral("Alt+Return"), [this, urls] { properties(urls); });
    popup(menu);
}
