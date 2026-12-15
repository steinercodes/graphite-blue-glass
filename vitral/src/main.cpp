// Vitral: gerenciador de arquivos do Graphite Blue Glass (ADR 0014).
#include "foldermodel.h"
#include "operations.h"
#include "placesmodel.h"
#include "theme.h"
#include "thumbnails.h"

#include <KAboutData>
#include <KWindowEffects>

#include <QApplication>
#include <QCommandLineParser>
#include <QDir>
#include <QIcon>
#include <QPainterPath>
#include <QQmlApplicationEngine>
#include <QQmlContext>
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
    KAboutData about(QStringLiteral("vitral"),
                     QStringLiteral("Vitral"),
                     QStringLiteral("0.1.0"),
                     QStringLiteral("Gerenciador de arquivos do Graphite Blue Glass"),
                     KAboutLicense::GPL_V3);
    about.setDesktopFileName(QStringLiteral("org.graphiteblue.vitral"));
    KAboutData::setApplicationData(about);
    QApplication::setWindowIcon(QIcon::fromTheme(QStringLiteral("system-file-manager")));

    QCommandLineParser parser;
    about.setupCommandLine(&parser);
    parser.addPositionalArgument(QStringLiteral("url"), QStringLiteral("Pasta a abrir (padrão: a pasta pessoal)."), QStringLiteral("[url]"));
    const QCommandLineOption themeOption(QStringLiteral("theme"), QStringLiteral("Arquivo do tema (padrão: vitral/theme.json nas pastas de dados)."), QStringLiteral("arquivo"));
    const QCommandLineOption viewOption(QStringLiteral("view"), QStringLiteral("grid ou list."), QStringLiteral("modo"), QStringLiteral("grid"));
    const QCommandLineOption shotOption(QStringLiteral("screenshot"), QStringLiteral("Salva uma captura da janela e sai (verificação)."), QStringLiteral("arquivo"));
    parser.addOptions({themeOption, viewOption, shotOption});
    parser.process(app);
    about.processCommandLine(&parser);

    const QString themePath = parser.isSet(themeOption) ? parser.value(themeOption) : Theme::defaultPath();
    if (themePath.isEmpty()) {
        qCritical("Erro: tema do Vitral não encontrado (vitral/theme.json). Instale o tema ou use --theme build/glass/vitral/theme.json.");
        return 1;
    }
    Theme theme(themePath);
    if (!theme.isValid()) {
        qCritical("Erro: %s", qPrintable(theme.error()));
        return 1;
    }
    const QStringList args = parser.positionalArguments();
    const QUrl start = args.isEmpty() ? QUrl::fromLocalFile(QDir::homePath()) : QUrl::fromUserInput(args.first(), QDir::currentPath(), QUrl::AssumeLocalFile);

    if (qEnvironmentVariableIsEmpty("QT_QUICK_CONTROLS_STYLE")) {
        QQuickStyle::setStyle(QStringLiteral("Basic")); // controles desenhados pelo app, com o tema
    }

    PlacesModel places;
    FolderModel folder;
    Operations operations;
    folder.setPlaceLabel([&places](const QUrl &url) {
        return places.labelFor(url);
    });
    QObject::connect(&folder, &FolderModel::openRequested, &operations, &Operations::openItem);
    QObject::connect(&places, &PlacesModel::ready, &folder, &FolderModel::setUrl);
    QObject::connect(&places, &PlacesModel::message, &operations, &Operations::message);
    // Um item criado aparece selecionado, já pedindo o nome; um renomeado, só selecionado.
    QObject::connect(&operations, &Operations::created, &folder, [&folder](const QUrl &url) {
        folder.selectWhenListed(url, true);
    });
    QObject::connect(&operations, &Operations::renamed, &folder, [&folder](const QUrl &url) {
        folder.selectWhenListed(url, false);
    });
    QObject::connect(&folder, &FolderModel::urlChanged, &operations, [&] {
        operations.updateSpace(folder.url().isLocalFile() ? folder.url() : QUrl::fromLocalFile(QDir::homePath()));
    });

    QQmlApplicationEngine engine;
    engine.addImageProvider(QStringLiteral("thumb"), new ThumbnailProvider);
    engine.setInitialProperties({
        {QStringLiteral("theme"), QVariant::fromValue(&theme)},
        {QStringLiteral("folder"), QVariant::fromValue(&folder)},
        {QStringLiteral("places"), QVariant::fromValue(&places)},
        {QStringLiteral("operations"), QVariant::fromValue(&operations)},
        {QStringLiteral("initialView"), parser.value(viewOption)},
    });
    engine.load(QUrl(QStringLiteral("qrc:/vitral/qml/Main.qml")));
    if (engine.rootObjects().isEmpty()) {
        qCritical("Erro: a interface QML não carregou (veja as mensagens acima).");
        return 1;
    }
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    operations.setWindow(window);
    folder.setUrl(start);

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
                qCritical("Erro: não foi possível salvar %s", qPrintable(target));
                QCoreApplication::exit(1);
                return;
            }
            QCoreApplication::quit();
        });
    }
    return app.exec();
}
