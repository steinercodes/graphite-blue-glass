// Itens de uma pasta (local, remota ou trash:/) para a QML, sobre o KDirModel do KIO:
// listagem assíncrona, atualização automática quando a pasta muda, ordenação natural com
// pastas primeiro (KDirSortFilterProxyModel), busca sem acentos, seleção e histórico.
#pragma once

#include <KDirSortFilterProxyModel>
#include <KFileItem>

#include <QItemSelectionModel>
#include <QPersistentModelIndex>
#include <QUrl>

#include <functional>

class KDirModel;
class DirCounter;
class GitStatus;

namespace KIO
{
class Job;
}

class FolderModel : public KDirSortFilterProxyModel
{
    Q_OBJECT
    Q_PROPERTY(QUrl url READ url WRITE setUrl NOTIFY urlChanged)
    Q_PROPERTY(QString title READ title NOTIFY urlChanged)
    Q_PROPERTY(QString location READ location NOTIFY urlChanged)
    // Como `location`, com "~" no lugar da pasta pessoal.
    Q_PROPERTY(QString shortLocation READ shortLocation NOTIFY urlChanged)
    Q_PROPERTY(QVariantList crumbs READ crumbs NOTIFY urlChanged)
    Q_PROPERTY(bool isSearch READ isSearch NOTIFY urlChanged)
    Q_PROPERTY(QString searchText READ searchText NOTIFY urlChanged)
    Q_PROPERTY(bool searchContent READ searchContent NOTIFY urlChanged)
    Q_PROPERTY(QUrl searchRoot READ searchRoot NOTIFY urlChanged)
    Q_PROPERTY(bool isTrash READ isTrash NOTIFY urlChanged)
    Q_PROPERTY(bool canBack READ canBack NOTIFY urlChanged)
    Q_PROPERTY(bool canForward READ canForward NOTIFY urlChanged)
    Q_PROPERTY(bool canUp READ canUp NOTIFY urlChanged)
    Q_PROPERTY(bool loading READ loading NOTIFY loadingChanged)
    Q_PROPERTY(QString error READ error NOTIFY loadingChanged)
    Q_PROPERTY(int count READ count NOTIFY countChanged)
    Q_PROPERTY(QString query READ query WRITE setQuery NOTIFY viewChanged)
    Q_PROPERTY(QString sortKey READ sortKey NOTIFY viewChanged)
    Q_PROPERTY(bool sortDescending READ sortDescending NOTIFY viewChanged)
    Q_PROPERTY(bool showHidden READ showHidden WRITE setShowHidden NOTIFY viewChanged)
    Q_PROPERTY(int selectedCount READ selectedCount NOTIFY selectionChanged)
    Q_PROPERTY(int currentRow READ currentRow NOTIFY selectionChanged)
    Q_PROPERTY(QString statusText READ statusText NOTIFY selectionChanged)
    Q_PROPERTY(QVariantMap details READ details NOTIFY selectionChanged)
    // Ramo do Git da pasta (vazio fora de um repositório).
    Q_PROPERTY(QString branch READ branch NOTIFY vcsChanged)

public:
    enum Roles {
        NameRole = Qt::UserRole + 100,
        UrlRole,
        IsDirRole,
        IsHiddenRole,
        IsLinkRole,
        GlyphRole,
        TintRole,
        KindLabelRole,
        IconNameRole,
        SubtitleRole,
        SizeTextRole,
        ModifiedTextRole,
        SelectedRole,
        PreviewableRole,
        PreviewKeyRole,
        VcsRole,
    };
    Q_ENUM(Roles)

    explicit FolderModel(QObject *parent = nullptr);
    ~FolderModel() override;

    QHash<int, QByteArray> roleNames() const override;
    QVariant data(const QModelIndex &index, int role) const override;

    QUrl url() const { return m_url; }
    // Navega para `url` (entra no histórico). Também chamado da QML (caminho, colunas).
    Q_INVOKABLE void setUrl(const QUrl &url);
    QString title() const;
    QString location() const;
    QString shortLocation() const;
    // Partes do caminho para a barra de endereço: [{label, url, place}], da pasta de um local
    // conhecido (ou da raiz) até a atual. `place` marca a primeira, mostrada com o símbolo.
    QVariantList crumbs() const;
    // Busca em subpastas pelo worker filenamesearch do KIO (o mesmo do Dolphin).
    bool isSearch() const { return m_url.scheme() == QLatin1String("filenamesearch"); }
    QString searchText() const;
    bool searchContent() const;
    // Pasta onde a busca começa (a atual, fora de uma busca).
    QUrl searchRoot() const;
    bool isTrash() const { return m_url.scheme() == QLatin1String("trash"); }
    bool canBack() const { return !m_back.isEmpty(); }
    bool canForward() const { return !m_forward.isEmpty(); }
    bool canUp() const;
    bool loading() const { return m_loading; }
    QString error() const { return m_error; }
    int count() const { return rowCount(); }
    QString query() const { return m_query; }
    void setQuery(const QString &query);
    QString sortKey() const;
    bool sortDescending() const { return sortOrder() == Qt::DescendingOrder; }
    bool showHidden() const;
    void setShowHidden(bool show);
    int selectedCount() const;
    int currentRow() const;
    QString statusText() const;
    QVariantMap details() const;
    QString branch() const;

    // Rótulo dos locais conhecidos ("Pasta Pessoal") para o título; dado pelo PlacesModel.
    void setPlaceLabel(std::function<QString(const QUrl &)> label) { m_placeLabel = std::move(label); }

    KFileItem itemAt(int row) const;
    KFileItemList selectedItems() const;
    Q_INVOKABLE QList<QUrl> selectedUrls() const;
    int rowForUrl(const QUrl &url) const;
    // Seleciona `url` assim que o KDirLister a mostrar (um item recém-criado chega depois do
    // fim do job); com `rename`, emite renameRequested com a linha.
    void selectWhenListed(const QUrl &url, bool rename);
    // Seleciona `items` (da pasta atual) assim que a listagem os mostrar ("mostrar na pasta").
    void showItems(const QList<QUrl> &items);

    Q_INVOKABLE void back();
    Q_INVOKABLE void forward();
    Q_INVOKABLE void up();
    Q_INVOKABLE void goHome();
    Q_INVOKABLE void reload();
    Q_INVOKABLE void activate(int row);
    // Endereço digitado: caminho absoluto ou relativo à pasta atual, "~", ou uma URL (sftp:,
    // smb: etc.). Um arquivo abre a pasta dele com o arquivo selecionado.
    Q_INVOKABLE void openLocation(const QString &text);
    // Busca `text` nos nomes (ou, com `content`, dentro dos arquivos) desta pasta e das
    // subpastas. Texto vazio sai da busca.
    Q_INVOKABLE void search(const QString &text, bool content);
    // Pede uma aba nova com `url` (botão do meio, "Abrir em nova aba"); o TabModel atende.
    Q_INVOKABLE void openInNewTab(const QUrl &url) { Q_EMIT newTabRequested(url); }
    Q_INVOKABLE void setSort(const QString &key);
    Q_INVOKABLE void toggleHidden() { setShowHidden(!showHidden()); }
    // how: "single" (clique), "toggle" (Ctrl+clique), "range" (Shift+clique), "extend" (Shift+setas)
    Q_INVOKABLE void select(int row, const QString &how);
    Q_INVOKABLE void selectUrls(const QList<QUrl> &urls);
    // Seleção por retângulo: as linhas dadas, somadas à seleção atual com `add` (Ctrl).
    Q_INVOKABLE void selectRows(const QList<int> &rows, bool add);
    Q_INVOKABLE bool isDirAt(int row) const;
    Q_INVOKABLE QList<int> selectedRows() const;
    Q_INVOKABLE void selectAll();
    Q_INVOKABLE void clearSelection();
    Q_INVOKABLE void invertSelection();
    Q_INVOKABLE QString nameAt(int row) const;
    Q_INVOKABLE QUrl urlAt(int row) const;
    // Primeira linha cujo nome começa com `prefix` a partir de `from` (digitar para achar).
    Q_INVOKABLE int findPrefix(const QString &prefix, int from) const;

Q_SIGNALS:
    void urlChanged();
    void loadingChanged();
    void countChanged();
    void viewChanged();
    void selectionChanged();
    void vcsChanged();
    void openRequested(const KFileItem &item);
    void renameRequested(int row);
    // Uma seleção feita pelo app (não pelo usuário) quer a linha à vista.
    void revealRequested(int row);
    void newTabRequested(const QUrl &url);

protected:
    bool filterAcceptsRow(int sourceRow, const QModelIndex &sourceParent) const override;

private:
    void go(const QUrl &url, bool remember);
    void onCounted(const QString &path);
    void onSelection(const QItemSelection &selected, const QItemSelection &deselected);
    void checkPending();
    QString subtitle(const KFileItem &item) const;
    QString countText(const KFileItem &item) const;

    KDirModel *m_dirModel;
    DirCounter *m_counter;
    GitStatus *m_git;
    QItemSelectionModel m_selection;
    QUrl m_url;
    QList<QUrl> m_back;
    QList<QUrl> m_forward;
    QString m_query;
    QString m_error;
    bool m_loading = false;
    // Âncora do Shift+clique: segue o item quando a lista muda (arquivo novo, nova ordem).
    QPersistentModelIndex m_anchor;
    QList<QUrl> m_restoreSelection; // seleção a restaurar quando a listagem terminar
    QUrl m_pendingUrl; // selectWhenListed
    bool m_pendingRename = false;
    std::function<QString(const QUrl &)> m_placeLabel;
};
