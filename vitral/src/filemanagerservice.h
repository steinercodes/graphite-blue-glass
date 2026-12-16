// Interface D-Bus org.freedesktop.FileManager1 (a mesma do Dolphin e do Nautilus): é por ela
// que o navegador ("mostrar na pasta"), o Kate, o Plasma e outros apps pedem ao gerenciador de
// arquivos para abrir pastas, mostrar arquivos selecionados ou as propriedades deles.
// Também atende uma segunda execução de `vitral pasta...` (KDBusService::activateRequested).
#pragma once

#include <QObject>
#include <QPointer>
#include <QUrl>

#include <functional>

class TabModel;
class Operations;
class FolderModel;

class FileManagerService : public QObject
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.freedesktop.FileManager1")

public:
    // `raise` mostra e ativa a janela com o token de ativação recebido (vazio se não veio).
    FileManagerService(TabModel *tabs, Operations *operations, std::function<void(const QString &token)> raise, QObject *parent = nullptr);

    // URL de uma entrada de um pedido: URL com esquema ou caminho absoluto (alguns aplicativos
    // mandam "/home/..."). Inválida para o resto.
    static QUrl urlFromRequest(const QString &uri);
    // Itens agrupados pela pasta que os contém, na ordem em que a pasta aparece pela primeira
    // vez. Entradas que não são URLs válidas ficam de fora.
    static QList<std::pair<QUrl, QList<QUrl>>> groupByFolder(const QStringList &uris);
    // URL de um argumento: URL completa ou caminho (relativo a `workingDirectory`).
    static QUrl urlFromArgument(const QString &argument, const QString &workingDirectory);

    // Abre um argumento da linha de comando numa aba nova: uma pasta, ou a pasta de um arquivo
    // local com ele selecionado ("vitral foto.png").
    static void openArgument(TabModel *tabs, const QUrl &url);
    // Abre os argumentos de uma segunda execução do vitral, cada um numa aba.
    void openArguments(const QList<QUrl> &urls, const QString &token);
    // Modo --daemon: a aba ativa agora é provisória. O primeiro pedido que abrir abas a fecha;
    // qualquer pedido que mostre a janela a torna uma aba comum.
    void setPlaceholder(bool placeholder);

public Q_SLOTS:
    Q_SCRIPTABLE void ShowFolders(const QStringList &uriList, const QString &startUpId);
    Q_SCRIPTABLE void ShowItems(const QStringList &uriList, const QString &startUpId);
    Q_SCRIPTABLE void ShowItemProperties(const QStringList &uriList, const QString &startUpId);

private:
    // Fim de um pedido que mostra a janela: a aba provisória sai se outras abas foram abertas
    // (pela identidade dela, não pela posição) e, de qualquer jeito, deixa de ser provisória.
    void finishRequest(bool opened, const QString &token);

    TabModel *m_tabs;
    Operations *m_operations;
    std::function<void(const QString &)> m_raise;
    QPointer<FolderModel> m_placeholder;
};
