// Locais da barra lateral sobre o KFilePlacesModel: os mesmos locais do Dolphin e do
// diálogo de arquivos do KDE (pastas favoritas, rede, dispositivos e mídias removíveis).
// Adicionar ou remover um local aqui vale também lá. A lixeira sai da lista e fica no
// rodapé da barra, com a contagem ao vivo.
#pragma once

#include <QSortFilterProxyModel>
#include <QUrl>

class DirCounter;
class KCoreDirLister;
class KFilePlacesModel;

class PlacesModel : public QSortFilterProxyModel
{
    Q_OBJECT
    Q_PROPERTY(int trashCount READ trashCount NOTIFY trashChanged)

public:
    enum Roles {
        LabelRole = Qt::UserRole + 200,
        UrlRole,
        GlyphRole,
        TintRole,
        CountRole,
        SectionRole,
        SetupNeededRole,
        EjectableRole,
    };

    explicit PlacesModel(QObject *parent = nullptr);

    QHash<int, QByteArray> roleNames() const override;
    QVariant data(const QModelIndex &index, int role) const override;

    int trashCount() const { return m_trashCount; }

    // Rótulo do local com esta URL ("Pasta Pessoal"), para o título da pasta; vazio se não for local.
    QString labelFor(const QUrl &url) const;

    // Símbolo e cor do tema para um nome de ícone do KDE (user-home, folder-download...).
    static QString glyphFor(const QString &iconName);
    static QString tintFor(const QString &glyph);

    // Abre o local: monta o dispositivo se preciso e emite `ready` com a URL.
    Q_INVOKABLE void activate(int row);
    Q_INVOKABLE void eject(int row);
    Q_INVOKABLE void addPlace(const QUrl &url);
    Q_INVOKABLE void removePlace(int row);

Q_SIGNALS:
    void trashChanged();
    void ready(const QUrl &url);
    void message(const QString &text, bool isError);

protected:
    bool filterAcceptsRow(int sourceRow, const QModelIndex &sourceParent) const override;

private:
    void countTrash();

    KFilePlacesModel *m_places;
    DirCounter *m_counter;
    KCoreDirLister *m_trash;
    int m_trashCount = 0;
};
