// Abas do Vitral. Cada aba tem um ou dois painéis (painel dividido, F3), e cada painel é um
// FolderModel com a própria pasta, histórico e seleção. A barra de ferramentas, os detalhes
// e os atalhos agem sobre o painel ativo (`activeFolder`).
#pragma once

#include "foldermodel.h"

#include <QAbstractListModel>
#include <QPointer>
#include <QUrl>

#include <functional>

class TabModel : public QAbstractListModel
{
    Q_OBJECT
    Q_PROPERTY(int count READ count NOTIFY countChanged)
    Q_PROPERTY(int current READ current WRITE setCurrent NOTIFY currentChanged)
    Q_PROPERTY(FolderModel *activeFolder READ activeFolder NOTIFY activeChanged)
    Q_PROPERTY(bool split READ split NOTIFY activeChanged)
    Q_PROPERTY(bool canReopen READ canReopen NOTIFY closedChanged)

public:
    enum Roles {
        TitleRole = Qt::UserRole + 1,
        PrimaryRole,
        SecondaryRole,
        SplitRole,
    };
    Q_ENUM(Roles)

    // Cria um painel já ligado ao resto do app (rótulos dos locais, abrir arquivos).
    using Factory = std::function<FolderModel *(QObject *parent)>;
    explicit TabModel(Factory factory, QObject *parent = nullptr);
    ~TabModel() override;

    int rowCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index, int role) const override;
    QHash<int, QByteArray> roleNames() const override;

    int count() const { return int(m_tabs.size()); }
    int current() const { return m_current; }
    void setCurrent(int index);
    FolderModel *activeFolder() const;
    bool split() const;
    bool canReopen() const { return !m_closed.isEmpty(); }
    // Todos os painéis abertos, de todas as abas.
    QList<FolderModel *> folders() const;

    // Nova aba logo depois da atual, com `url`.
    Q_INVOKABLE void openTab(const QUrl &url, bool activate = true);
    // Fecha a aba; fechar a última pede para fechar a janela (lastTabClosed).
    Q_INVOKABLE void closeTab(int index);
    Q_INVOKABLE void reopenClosed();
    Q_INVOKABLE void moveTab(int from, int to);
    Q_INVOKABLE void next();
    Q_INVOKABLE void previous();
    // Liga o painel dividido (o novo lado abre a mesma pasta e fica ativo) ou fecha o painel
    // ativo, como o botão "Dividir"/"Fechar" do Dolphin.
    Q_INVOKABLE void toggleSplit();
    // Torna ativo o painel `folder` (clique ou foco nele), trocando de aba se preciso.
    Q_INVOKABLE void setActive(FolderModel *folder);
    // O outro painel da aba dividida, ou nulo: destino de "Copiar/Mover para o outro painel".
    Q_INVOKABLE FolderModel *otherFolder() const;

Q_SIGNALS:
    void countChanged();
    void currentChanged();
    void activeChanged();
    // A pasta do painel ativo mudou (ou o painel ativo mudou).
    void activeUrlChanged();
    void closedChanged();
    void lastTabClosed();

private:
    struct Tab {
        FolderModel *primary = nullptr;
        FolderModel *secondary = nullptr;
        bool secondaryActive = false;
    };

    FolderModel *create(const QUrl &url);
    void dispose(FolderModel *folder);
    int tabOf(const FolderModel *folder) const;
    void titleChanged(const FolderModel *folder);

    Factory m_factory;
    QList<Tab> m_tabs;
    int m_current = -1;
    QList<QList<QUrl>> m_closed; // abas fechadas, para Ctrl+Shift+T (pastas de cada painel)
};
