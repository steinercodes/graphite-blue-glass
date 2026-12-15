// Operações de arquivo do Vitral, todas pelo KIO:
// - copiar, mover, colar, lixeira, restaurar, excluir, criar e renomear são jobs do KIO,
//   com progresso nas notificações do Plasma e o diálogo de conflitos do KDE;
// - o que pode ser desfeito vai para o FileUndoManager (o mesmo do Dolphin: Ctrl+Z
//   desfaz também o que foi feito lá);
// - a área de transferência usa o formato do KDE (URLs e application/x-kde-cutselection).
// Nada sobrescreve sem perguntar: criar e renomear recusam nomes existentes.
#pragma once

#include <KFileItem>

#include <QObject>
#include <QPointer>
#include <QUrl>

class FolderModel;
class KJob;
class QMenu;
#include <QWindow>

class Operations : public QObject
{
    Q_OBJECT
    Q_PROPERTY(bool canPaste READ canPaste NOTIFY clipboardChanged)
    Q_PROPERTY(bool canUndo READ canUndo NOTIFY undoChanged)
    Q_PROPERTY(QString undoText READ undoText NOTIFY undoChanged)
    Q_PROPERTY(QString freeSpace READ freeSpace NOTIFY spaceChanged)
    Q_PROPERTY(double usedFraction READ usedFraction NOTIFY spaceChanged)

public:
    explicit Operations(QObject *parent = nullptr);

    bool canPaste() const;
    bool canUndo() const;
    QString undoText() const;
    QString freeSpace() const { return m_freeSpace; }
    double usedFraction() const { return m_usedFraction; }

    // Janela dona dos diálogos do KIO (conflitos, erros); a principal do app.
    void setWindow(QWindow *window) { m_window = window; }

    Q_INVOKABLE void copy(const QList<QUrl> &urls);
    Q_INVOKABLE void cut(const QList<QUrl> &urls);
    Q_INVOKABLE void paste(const QUrl &folder);
    Q_INVOKABLE void copyTo(const QList<QUrl> &urls, const QUrl &folder);
    Q_INVOKABLE void moveTo(const QList<QUrl> &urls, const QUrl &folder);
    Q_INVOKABLE void trash(const QList<QUrl> &urls);
    Q_INVOKABLE void deletePermanently(const QList<QUrl> &urls);
    Q_INVOKABLE void restore(const QList<QUrl> &urls);
    Q_INVOKABLE void emptyTrash();
    Q_INVOKABLE void newFolder(const QUrl &folder);
    Q_INVOKABLE void newFile(const QUrl &folder);
    Q_INVOKABLE void rename(const QUrl &url, const QString &name);
    Q_INVOKABLE void undo();
    Q_INVOKABLE void open(const QUrl &url);
    Q_INVOKABLE void openWith(const QList<QUrl> &urls);
    Q_INVOKABLE void properties(const QList<QUrl> &urls);
    Q_INVOKABLE void openTerminal(const QUrl &folder);
    Q_INVOKABLE void updateSpace(const QUrl &folder);
    Q_INVOKABLE void copyLocation(const QList<QUrl> &urls);

    // Menu de contexto completo: ações do Vitral, "Abrir com" e as ações de serviço dos
    // outros aplicativos (Ark, Kate etc.), como no Dolphin. `row` < 0: menu da pasta.
    Q_INVOKABLE void contextMenu(FolderModel *model, int row);

    void openItem(const KFileItem &item);

Q_SIGNALS:
    void clipboardChanged();
    void undoChanged();
    void spaceChanged();
    void message(const QString &text, bool isError);
    // Um item novo (pasta ou arquivo) foi criado: a interface seleciona e pede o nome.
    void created(const QUrl &url);
    void renamed(const QUrl &url);
    // Pedidos do menu de contexto que a interface trata (diálogos próprios).
    void renameRequested(int row);
    void deleteRequested(const QList<QUrl> &urls);
    void emptyTrashRequested();
    void newTabRequested(const QUrl &url);

private:
    void watch(KJob *job, const QString &success = {});
    void create(const QUrl &folder, bool isFile);
    void popup(QMenu *menu);

    QPointer<QWindow> m_window;
    QString m_freeSpace;
    double m_usedFraction = 0.0;
};
