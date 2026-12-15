// Interface D-Bus org.freedesktop.FileManager1 (a mesma do Dolphin e do Nautilus): é por ela
// que o navegador ("mostrar na pasta"), o Kate, o Plasma e outros apps pedem ao gerenciador de
// arquivos para abrir pastas, mostrar arquivos selecionados ou as propriedades deles.
// Também atende uma segunda execução de `vitral pasta...` (KDBusService::activateRequested).
#pragma once

#include <QObject>
#include <QUrl>

#include <functional>

class TabModel;
class Operations;

class FileManagerService : public QObject
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.freedesktop.FileManager1")

public:
    // `raise` mostra e ativa a janela com o token de ativação recebido (vazio se não veio).
    FileManagerService(TabModel *tabs, Operations *operations, std::function<void(const QString &token)> raise, QObject *parent = nullptr);

    // Itens agrupados pela pasta que os contém, na ordem em que a pasta aparece pela primeira
    // vez. Entradas que não são URLs válidas ficam de fora.
    static QList<std::pair<QUrl, QList<QUrl>>> groupByFolder(const QStringList &uris);
    // URL de um argumento: URL completa ou caminho (relativo a `workingDirectory`).
    static QUrl urlFromArgument(const QString &argument, const QString &workingDirectory);

    // Abre pastas em abas novas (os argumentos de uma segunda execução do vitral).
    void openFolders(const QList<QUrl> &folders, const QString &token);
    // Modo --daemon: a primeira aba é provisória e sai quando chegar o primeiro pedido.
    void setPlaceholder(bool placeholder) { m_placeholder = placeholder; }

public Q_SLOTS:
    Q_SCRIPTABLE void ShowFolders(const QStringList &uriList, const QString &startUpId);
    Q_SCRIPTABLE void ShowItems(const QStringList &uriList, const QString &startUpId);
    Q_SCRIPTABLE void ShowItemProperties(const QStringList &uriList, const QString &startUpId);

private:
    // Antes do primeiro pedido, a janela do modo --daemon está escondida com uma aba provisória:
    // ela sai quando as abas pedidas chegam.
    void replacePlaceholder(int before);

    TabModel *m_tabs;
    Operations *m_operations;
    std::function<void(const QString &)> m_raise;
    bool m_placeholder = false;
};
