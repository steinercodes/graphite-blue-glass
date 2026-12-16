// Vitral: gerenciador de arquivos do Matiz (ADR 0014).
#include "filemanagerservice.h"
#include "foldermodel.h"
#include "i18n.h"
#include "operations.h"
#include "placesmodel.h"
#include "tabmodel.h"
#include "theme.h"
#include "thumbnails.h"

#include <KAboutData>
#include <KApplicationTrader>
#include <KDBusService>
#include <KWindowEffects>
#include <KWindowSystem>

#include <QApplication>
#include <QCommandLineParser>
#include <QDBusConnection>
#include <QDBusConnectionInterface>
#include <QDBusError>
#include <QDir>
#include <QIcon>
#include <QLocale>
#include <QPainterPath>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QRegion>
#include <QTimer>

namespace
{
// Blur do KWin atrás da janela, na área arredondada, só no Glass e se o efeito estiver
// carregado. Sem ele, a janela fica só translúcida.
void updateBlur(QQuickWindow *window, const Theme &theme)
{
    const QVariantMap data = theme.data();
    const bool wanted = data.value(QStringLiteral("blur")).toBool() && KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind);
    const bool maximized = window->visibility() == QWindow::Maximized || window->visibility() == QWindow::FullScreen;
    const int radius = maximized ? 0 : data.value(QStringLiteral("geometry")).toMap().value(QStringLiteral("radius_window")).toInt();
    QPainterPath outline;
    outline.addRoundedRect(QRectF(0, 0, window->width(), window->height()), radius, radius);
    KWindowEffects::enableBlurBehind(window, wanted, QRegion(outline.toFillPolygon().toPolygon()));
}
} // namespace

int main(int argc, char **argv)
{
    QApplication app(argc, argv);
    // Idioma dos textos: o do sistema (ADR 0019), antes de qualquer texto, inclusive o do --help.
    QString languageError;
    if (!Vitral::loadLanguage(Vitral::chooseLanguage(QLocale::system().uiLanguages()), &languageError)) {
        qWarning("Vitral: %s; textos em português.", qPrintable(languageError));
    }
    KAboutData about(QStringLiteral("vitral"),
                     QStringLiteral("Vitral"),
                     QStringLiteral("0.1.0"),
                     T("Gerenciador de arquivos do Matiz"),
                     KAboutLicense::GPL_V3);
    about.setDesktopFileName(QStringLiteral("org.graphiteblue.vitral"));
    about.setOrganizationDomain(QByteArrayLiteral("graphiteblue.org")); // D-Bus: org.graphiteblue.vitral
    KAboutData::setApplicationData(about);
    QApplication::setWindowIcon(QIcon::fromTheme(QStringLiteral("system-file-manager")));

    QCommandLineParser parser;
    about.setupCommandLine(&parser);
    parser.addPositionalArgument(QStringLiteral("urls"), T("Pastas a abrir, uma aba para cada (padrão: a pasta pessoal)."), QStringLiteral("[url...]"));
    const QCommandLineOption themeOption(QStringLiteral("theme"), T("Arquivo do tema (padrão: vitral/theme.json nas pastas de dados)."), T("arquivo"));
    const QCommandLineOption viewOption(QStringLiteral("view"), T("grid, list ou columns."), T("modo"), QStringLiteral("grid"));
    const QCommandLineOption shotOption(QStringLiteral("screenshot"), T("Salva uma captura da janela e sai (verificação)."), T("arquivo"));
    const QCommandLineOption splitOption(QStringLiteral("split"), T("Abre com o painel dividido."));
    const QCommandLineOption daemonOption(QStringLiteral("daemon"),
                                          T("Espera, sem janela, pelos pedidos do D-Bus (org.freedesktop.FileManager1)."));
    parser.addOptions({themeOption, viewOption, shotOption, splitOption, daemonOption});
    parser.process(app);
    about.processCommandLine(&parser);

    const QString themePath = parser.isSet(themeOption) ? parser.value(themeOption) : Theme::defaultPath();
    if (themePath.isEmpty()) {
        qCritical("%s", qPrintable(T("Erro: tema do Vitral não encontrado (vitral/theme.json). Instale o tema ou use --theme build/obsidiana/glass/vitral/theme.json.")));
        return 1;
    }
    Theme theme(themePath);
    if (!theme.isValid()) {
        qCritical("%s", qPrintable(T("Erro: %1").arg(theme.error())));
        return 1;
    }
    // Uma janela só: outra execução do vitral (com pastas ou não) vira abas nesta, pelo D-Bus.
    // A verificação por captura (--screenshot) roda sozinha, sem D-Bus.
    const bool screenshot = parser.isSet(shotOption);
    const bool daemon = parser.isSet(daemonOption) && !screenshot;
    if (daemon) {
        // Sem janela visível, o fim de um job do KIO (que segura o app com um QEventLoopLocker)
        // encerraria o app no Qt 6. Fechar a janela, depois que ela aparecer, ainda encerra.
        app.setQuitLockEnabled(false);
    }
    std::unique_ptr<KDBusService> unique;
    if (!screenshot) {
        unique = std::make_unique<KDBusService>(KDBusService::Unique); // sai aqui se já houver um Vitral
    }

    QList<QUrl> starts;
    for (const QString &arg : parser.positionalArguments()) {
        starts.append(FileManagerService::urlFromArgument(arg, QDir::currentPath()));
    }
    if (starts.isEmpty()) {
        starts.append(QUrl::fromLocalFile(QDir::homePath()));
    }

    if (qEnvironmentVariableIsEmpty("QT_QUICK_CONTROLS_STYLE")) {
        QQuickStyle::setStyle(QStringLiteral("Basic")); // controles desenhados pelo app, com o tema
    }

    PlacesModel places;
    Operations operations;
    // Cada painel (abas e painel dividido) é um FolderModel ligado aos locais e às operações.
    TabModel tabs([&places, &operations](QObject *parent) {
        auto *folder = new FolderModel(parent);
        folder->setPlaceLabel([&places](const QUrl &url) {
            return places.labelFor(url);
        });
        QObject::connect(folder, &FolderModel::openRequested, &operations, &Operations::openItem);
        return folder;
    });
    QObject::connect(&places, &PlacesModel::ready, &tabs, [&tabs](const QUrl &url) {
        if (FolderModel *folder = tabs.activeFolder()) {
            folder->setUrl(url);
        }
    });
    QObject::connect(&places, &PlacesModel::message, &operations, &Operations::message);
    // Um item criado aparece selecionado nos painéis que mostram a pasta dele; o painel
    // ativo (onde foi pedido) já pede o nome. Um renomeado só fica selecionado.
    auto selectNew = [&tabs](const QUrl &url, bool rename) {
        const QUrl parent = url.adjusted(QUrl::RemoveFilename | QUrl::StripTrailingSlash);
        FolderModel *active = tabs.activeFolder();
        for (FolderModel *folder : tabs.folders()) {
            if (folder->url() == parent) {
                folder->selectWhenListed(url, rename && folder == active);
            }
        }
    };
    QObject::connect(&operations, &Operations::created, &tabs, [selectNew](const QUrl &url) {
        selectNew(url, true);
    });
    QObject::connect(&operations, &Operations::renamed, &tabs, [selectNew](const QUrl &url) {
        selectNew(url, false);
    });
    QObject::connect(&operations, &Operations::newTabRequested, &tabs, [&tabs](const QUrl &url) {
        tabs.openTab(url, false);
    });
    QObject::connect(&tabs, &TabModel::activeUrlChanged, &operations, [&] {
        const FolderModel *folder = tabs.activeFolder();
        const QUrl url = folder ? folder->searchRoot() : QUrl();
        operations.updateSpace(url.isLocalFile() ? url : QUrl::fromLocalFile(QDir::homePath()));
    });
    for (const QUrl &url : std::as_const(starts)) {
        FileManagerService::openArgument(&tabs, url); // cada uma entra depois da anterior
    }
    tabs.setCurrent(0);
    if (parser.isSet(splitOption)) {
        tabs.toggleSplit();
    }
    // Painéis extras criados pela QML (a visão em colunas).
    qmlRegisterType<FolderModel>("Vitral", 1, 0, "FolderModel");

    QQmlApplicationEngine engine;
    Translator translator;
    engine.rootContext()->setContextProperty(QStringLiteral("i18n"), &translator);
    engine.addImageProvider(QStringLiteral("thumb"), new ThumbnailProvider);
    engine.setInitialProperties({
        {QStringLiteral("theme"), QVariant::fromValue(&theme)},
        {QStringLiteral("tabs"), QVariant::fromValue(&tabs)},
        {QStringLiteral("places"), QVariant::fromValue(&places)},
        {QStringLiteral("operations"), QVariant::fromValue(&operations)},
        {QStringLiteral("initialView"), parser.value(viewOption)},
        {QStringLiteral("startHidden"), daemon},
    });
    engine.load(QUrl(QStringLiteral("qrc:/vitral/qml/Main.qml")));
    if (engine.rootObjects().isEmpty()) {
        qCritical("%s", qPrintable(T("Erro: a interface QML não carregou (veja as mensagens acima).")));
        return 1;
    }
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    operations.setWindow(window);
    if (daemon) {
        // Depois que a janela aparece, fechar encerra como sempre, também se um job ainda estiver
        // rodando: o Qt espera o job, mas só sai no fim dele com a trava de saída ligada.
        QObject::connect(window, &QWindow::visibleChanged, &app, [&app](bool visible) {
            if (visible) {
                app.setQuitLockEnabled(true);
            }
        });
    }
    QObject::connect(&tabs, &TabModel::lastTabClosed, window, &QWindow::close);

    // Mostra e ativa a janela. No Wayland, a ativação precisa do token de quem pediu: vem no
    // pedido do D-Bus, ou no ambiente (XDG_ACTIVATION_TOKEN) quando é outra execução do vitral.
    auto raise = [window](const QString &token) {
        if (token.isEmpty()) {
            KWindowSystem::updateStartupId(window);
        } else {
            KWindowSystem::setCurrentXdgActivationToken(token);
        }
        window->show();
        KWindowSystem::activateWindow(window);
    };
    FileManagerService fileManager(&tabs, &operations, raise);
    fileManager.setPlaceholder(daemon);
    // Atende org.freedesktop.FileManager1 (uma vez por processo; sem dono, nada muda).
    bool claimed = false;
    auto claimFileManager = [&fileManager, &claimed] {
        if (claimed) {
            return;
        }
        QDBusConnection bus = QDBusConnection::sessionBus();
        if (!bus.registerObject(QStringLiteral("/org/freedesktop/FileManager1"), &fileManager, QDBusConnection::ExportScriptableSlots)) {
            qWarning("%s", qPrintable(T("Vitral: não deu para exportar /org/freedesktop/FileManager1: %1").arg(bus.lastError().message())));
            return;
        }
        claimed = true;
        if (bus.interface()->registerService(QStringLiteral("org.freedesktop.FileManager1"),
                                             QDBusConnectionInterface::DontQueueService,
                                             QDBusConnectionInterface::DontAllowReplacement)
            != QDBusConnectionInterface::ServiceRegistered) {
            qInfo("%s", qPrintable(T("Vitral: org.freedesktop.FileManager1 já tem dono (outro gerenciador de arquivos aberto); os pedidos seguem para ele.")));
        }
    };
    if (unique) {
        QObject::connect(unique.get(), &KDBusService::activateRequested, &fileManager,
                         [&fileManager, &parser, &daemonOption, &claimFileManager](const QStringList &arguments, const QString &workingDirectory) {
                             if (!parser.parse(arguments)) {
                                 qWarning("%s", qPrintable(T("Vitral: argumentos de outra execução ignorados: %1").arg(parser.errorText())));
                                 return;
                             }
                             if (parser.isSet(daemonOption)) {
                                 // O D-Bus iniciou um "vitral --daemon" para um pedido, e ele
                                 // encontrou esta janela: esta passa a atender os próximos.
                                 claimFileManager();
                                 return;
                             }
                             QList<QUrl> urls;
                             for (const QString &arg : parser.positionalArguments()) {
                                 urls.append(FileManagerService::urlFromArgument(arg, workingDirectory));
                             }
                             if (urls.isEmpty()) {
                                 urls.append(QUrl::fromLocalFile(QDir::homePath()));
                             }
                             fileManager.openArguments(urls, QString());
                         });
        // org.freedesktop.FileManager1 é do gerenciador de arquivos padrão: o Vitral só atende se
        // for ele (ou se o D-Bus o iniciou para isso, com --daemon). Com o Dolphin como padrão,
        // os pedidos continuam indo para o Dolphin.
        const KService::Ptr preferred = KApplicationTrader::preferredService(QStringLiteral("inode/directory"));
        const bool isDefault = preferred && preferred->desktopEntryName() == QLatin1String("org.graphiteblue.vitral");
        if (daemon || isDefault) {
            claimFileManager();
        }
    }

    if (QGuiApplication::platformName() == QLatin1String("wayland") || QGuiApplication::platformName() == QLatin1String("xcb")) {
        auto blur = [window, &theme] {
            updateBlur(window, theme);
        };
        QObject::connect(&theme, &Theme::changed, window, blur);
        QObject::connect(window, &QWindow::widthChanged, window, blur);
        QObject::connect(window, &QWindow::heightChanged, window, blur);
        QObject::connect(window, &QWindow::visibilityChanged, window, blur);
        QTimer::singleShot(0, window, blur);
    }
    if (parser.isSet(shotOption)) {
        const QString target = parser.value(shotOption);
        QTimer::singleShot(2000, window, [window, target] {
            if (!window->grabWindow().save(target)) {
                qCritical("%s", qPrintable(T("Erro: não foi possível salvar %1").arg(target)));
                QCoreApplication::exit(1);
                return;
            }
            QCoreApplication::quit();
        });
    }
    return app.exec();
}
