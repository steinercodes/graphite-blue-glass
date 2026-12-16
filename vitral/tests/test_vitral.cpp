// Testes do Vitral (QtTest). Rodam com HOME e XDG_*_HOME numa pasta temporária, definidos
// aqui antes de qualquer uso do KIO: os workers (file:, trash:) herdam o ambiente, então
// lixeira, locais e cache ficam na pasta do teste, nunca no perfil do usuário.
#include "dircounter.h"
#include "filemanagerservice.h"
#include "foldermodel.h"
#include "gitstatus.h"
#include "i18n.h"
#include "operations.h"
#include "placesmodel.h"
#include "tabmodel.h"
#include "text.h"
#include "theme.h"

#include <QApplication>
#include <QClipboard>
#include <QMenu>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLocale>
#include <QMimeData>
#include <QProcess>
#include <QSignalSpy>
#include <QStandardPaths>
#include <QTemporaryDir>
#include <QTest>

#include <algorithm>

using namespace Vitral;

namespace
{
constexpr int Timeout = 10000; // jobs do KIO rodam em processos à parte

void touch(const QString &path, const QByteArray &content = {})
{
    QFile file(path);
    QVERIFY2(file.open(QIODevice::WriteOnly), qPrintable(path));
    file.write(content);
}

bool git(const QString &dir, const QStringList &args)
{
    QProcess process;
    process.setWorkingDirectory(dir);
    process.start(QStringLiteral("git"),
                  QStringList{QStringLiteral("-c"), QStringLiteral("user.name=Teste"), QStringLiteral("-c"), QStringLiteral("user.email=teste@exemplo.invalid"),
                              QStringLiteral("-c"), QStringLiteral("commit.gpgsign=false"), QStringLiteral("-c"), QStringLiteral("core.hooksPath=/dev/null")}
                      + args);
    return process.waitForFinished(20000) && process.exitStatus() == QProcess::NormalExit && process.exitCode() == 0;
}

// O menu de contexto aberto agora (um QMenu de primeiro nível visível), ou nullptr.
QMenu *openMenu()
{
    for (QWidget *widget : QApplication::topLevelWidgets()) {
        if (auto *menu = qobject_cast<QMenu *>(widget); menu && menu->isVisible()) {
            return menu;
        }
    }
    return nullptr;
}

QAction *action(QMenu *menu, const QString &text)
{
    for (QAction *candidate : menu->actions()) {
        if (candidate->text() == text) {
            return candidate;
        }
    }
    qFatal("ação ausente no menu: %s", qPrintable(text));
}

QByteArray readAll(const QString &path)
{
    QFile file(path);
    return file.open(QIODevice::ReadOnly) ? file.readAll() : QByteArray("<não abriu>");
}

QStringList names(const FolderModel &model)
{
    QStringList result;
    for (int row = 0; row < model.rowCount(); ++row) {
        result.append(model.nameAt(row));
    }
    return result;
}
} // namespace

class TestVitral : public QObject
{
    Q_OBJECT

private:
    QTemporaryDir m_root;
    QString m_home;
    QString m_dir; // pasta de trabalho de cada teste

    void waitListed(FolderModel &model)
    {
        QTRY_VERIFY_WITH_TIMEOUT(!model.loading() && !model.url().isEmpty(), Timeout);
    }

private Q_SLOTS:
    void initTestCase()
    {
        QVERIFY(m_root.isValid());
        // Números e datas seguem o idioma (QLocale padrão); as asserções usam o português do Brasil.
        QLocale::setDefault(QLocale(QLocale::Portuguese, QLocale::Brazil));
        m_home = m_root.filePath(QStringLiteral("home"));
        QVERIFY(QDir().mkpath(m_home + QStringLiteral("/.config")));
        QVERIFY(QDir().mkpath(m_home + QStringLiteral("/.local/share")));
        qputenv("HOME", m_home.toUtf8());
        qputenv("XDG_CONFIG_HOME", (m_home + QStringLiteral("/.config")).toUtf8());
        qputenv("XDG_DATA_HOME", (m_home + QStringLiteral("/.local/share")).toUtf8());
        qputenv("XDG_CACHE_HOME", (m_home + QStringLiteral("/.cache")).toUtf8());
        QCOMPARE(QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation), m_home + QStringLiteral("/.local/share"));
    }

    void init()
    {
        static int counter = 0;
        m_dir = m_home + QStringLiteral("/caso%1").arg(++counter);
        QVERIFY(QDir().mkpath(m_dir));
    }

    // --- Funções puras -------------------------------------------------------------

    // Tradução (ADR 0019): o primeiro idioma suportado da lista; nenhum, inglês.
    void chooseLanguage_data()
    {
        QTest::addColumn<QStringList>("languages");
        QTest::addColumn<QString>("chosen");
        QTest::newRow("português do Brasil") << QStringList{QStringLiteral("pt-BR"), QStringLiteral("pt")} << "pt";
        QTest::newRow("alemão antes") << QStringList{QStringLiteral("de-Latn-DE"), QStringLiteral("en")} << "de";
        QTest::newRow("francês, depois italiano") << QStringList{QStringLiteral("fr-FR"), QStringLiteral("it_IT.UTF-8")} << "it";
        QTest::newRow("só francês") << QStringList{QStringLiteral("fr-FR"), QStringLiteral("fr")} << "en";
        QTest::newRow("localidade C") << QStringList{QStringLiteral("C")} << "en";
        QTest::newRow("vazia") << QStringList{} << "en";
        QTest::newRow("espanhol maiúsculo") << QStringList{QStringLiteral("ES-mx")} << "es";
    }

    void chooseLanguage()
    {
        QFETCH(QStringList, languages);
        QFETCH(QString, chosen);
        QCOMPARE(Vitral::chooseLanguage(languages), chosen);
    }

    void parsePo()
    {
        QString error;
        const QByteArray po = "# comentário\nmsgid \"\"\nmsgstr \"\"\n\"Language: de\\n\"\n\n"
                              "#: vitral/src/x.cpp:1\nmsgid \"Abrir %1\"\nmsgstr \"%1 öffnen\"\n\n"
                              "msgid \"Duas \"\n\"linhas\"\nmsgstr \"Zwei \"\n\"Zeilen \\\"x\\\"\"\n\n"
                              "msgid \"Sem tradução\"\nmsgstr \"\"\n";
        const QHash<QString, QString> entries = Vitral::parsePo(po, &error);
        QVERIFY2(error.isEmpty(), qPrintable(error));
        QCOMPARE(entries.size(), 2);
        QCOMPARE(entries.value(QStringLiteral("Abrir %1")), QStringLiteral("%1 öffnen"));
        QCOMPARE(entries.value(QStringLiteral("Duas linhas")), QStringLiteral("Zwei Zeilen \"x\""));
        QVERIFY(!entries.contains(QStringLiteral("Sem tradução")));

        QVERIFY(Vitral::parsePo("msgid \"a\"\nmsgstr sem aspas\n", &error).isEmpty());
        QVERIFY(error.contains(QStringLiteral("linha 2")));
        QVERIFY(Vitral::parsePo("msgstr \"b\"\n", &error).isEmpty());
        QVERIFY(!error.isEmpty());
    }

    // Os catálogos embutidos (i18n.qrc) são lidos sem erro e traduzem; o português não tem catálogo.
    void loadLanguage()
    {
        QString error;
        for (const QString &language : {QStringLiteral("en"), QStringLiteral("es"), QStringLiteral("it"), QStringLiteral("de")}) {
            QVERIFY2(Vitral::loadLanguage(language, &error), qPrintable(error));
            QVERIFY(T("Rede") != QStringLiteral("Rede"));
        }
        QVERIFY(Vitral::loadLanguage(QStringLiteral("pt"), &error));
        QCOMPARE(T("Rede"), QStringLiteral("Rede"));
        QVERIFY(!Vitral::loadLanguage(QStringLiteral("fr"), &error));
        QVERIFY(error.contains(QStringLiteral("fr.po")));
        QCOMPARE(T("Rede"), QStringLiteral("Rede"));
    }

    void kindOf_data()
    {
        QTest::addColumn<QString>("name");
        QTest::addColumn<QString>("mime");
        QTest::addColumn<bool>("isDir");
        QTest::addColumn<QString>("kind");
        QTest::newRow("pasta") << "Fotos" << "inode/directory" << true << "folder";
        QTest::newRow("script") << "deploy.sh" << "application/x-shellscript" << false << "script";
        QTest::newRow("código") << "main.CPP" << "text/x-c++src" << false << "code";
        QTest::newRow("compactado") << "backup.tar.zst" << "application/x-zstd-compressed-tar" << false << "archive";
        QTest::newRow("pdf") << "relatório.pdf" << "application/pdf" << false << "text";
        QTest::newRow("imagem") << "foto.JPG" << "image/jpeg" << false << "image";
        QTest::newRow("áudio") << "música.flac" << "audio/flac" << false << "audio";
        QTest::newRow("vídeo") << "filme.mkv" << "video/x-matroska" << false << "video";
        QTest::newRow("outro") << "dados.bin" << "application/octet-stream" << false << "file";
    }

    void kindOf()
    {
        QFETCH(QString, name);
        QFETCH(QString, mime);
        QFETCH(bool, isDir);
        QFETCH(QString, kind);
        const Kind result = Vitral::kindOf(name, mime, isDir);
        QCOMPARE(result.id, kind);
        QVERIFY(!result.glyph.isEmpty() && result.tint.startsWith(QLatin1String("color.")) && !result.label.isEmpty());
    }

    void foldAndMatches()
    {
        QCOMPARE(fold(QStringLiteral("Música Ação")), QStringLiteral("musica acao"));
        QVERIFY(matches(QStringLiteral("Música Nova.flac"), QStringLiteral("MUSICA")));
        QVERIFY(matches(QStringLiteral("Música Nova.flac"), QStringLiteral("nova  música")));
        QVERIFY(!matches(QStringLiteral("Música Nova.flac"), QStringLiteral("velha")));
        QVERIFY(matches(QStringLiteral("qualquer"), QStringLiteral("   ")));
    }

    void formatSize_data()
    {
        QTest::addColumn<qint64>("bytes");
        QTest::addColumn<QString>("text");
        QTest::newRow("0") << qint64(0) << "0 B";
        QTest::newRow("1023") << qint64(1023) << "1023 B";
        QTest::newRow("1 KB") << qint64(1024) << "1 KB";
        QTest::newRow("1,4 KB") << qint64(1434) << "1,4 KB";
        QTest::newRow("1,5 MB") << qint64(1536 * 1024) << "1,5 MB";
        QTest::newRow("5 TB") << qint64(5) * 1024 * 1024 * 1024 * 1024 << "5 TB";
    }

    void formatSize()
    {
        QFETCH(qint64, bytes);
        QFETCH(QString, text);
        QCOMPARE(Vitral::formatSize(bytes), text);
    }

    void labelsAndDates()
    {
        QCOMPARE(countLabel(1), QStringLiteral("1 item"));
        QCOMPARE(countLabel(2), QStringLiteral("2 itens"));
        QCOMPARE(countLabel(20200), QStringLiteral("20.200 itens"));
        QCOMPARE(countLabel(0), QStringLiteral("0 itens"));
        const QDateTime now(QDate(2026, 12, 15), QTime(18, 0));
        QCOMPARE(formatDate(QDateTime(QDate(2026, 12, 15), QTime(9, 5)), now), QStringLiteral("Hoje, 09:05"));
        QCOMPARE(formatDate(QDateTime(QDate(2026, 12, 14), QTime(23, 0)), now), QStringLiteral("Ontem, 23:00"));
        QCOMPARE(formatDate(QDateTime(QDate(2026, 3, 2), QTime(9, 5)), now), QStringLiteral("02/03/2026 09:05"));
    }

    void uniqueNames()
    {
        QSet<QString> taken{QStringLiteral("Nova pasta"), QStringLiteral("Nova pasta 2"), QStringLiteral("Novo arquivo.txt"),
                            QStringLiteral(".bashrc"), QStringLiteral("a.tar.gz")};
        auto exists = [&taken](const QString &name) {
            return taken.contains(name);
        };
        QCOMPARE(uniqueName(QStringLiteral("Livre"), false, exists), QStringLiteral("Livre"));
        QCOMPARE(uniqueName(QStringLiteral("Nova pasta"), false, exists), QStringLiteral("Nova pasta 3"));
        QCOMPARE(uniqueName(QStringLiteral("Novo arquivo.txt"), true, exists), QStringLiteral("Novo arquivo 2.txt"));
        QCOMPARE(uniqueName(QStringLiteral(".bashrc"), true, exists), QStringLiteral(".bashrc 2"));
        QCOMPARE(uniqueName(QStringLiteral("a.tar.gz"), true, exists), QStringLiteral("a 2.tar.gz"));
    }

    void nameProblems()
    {
        for (const QString &bad : {QString(), QStringLiteral(" nome"), QStringLiteral("nome "), QStringLiteral("a/b"), QStringLiteral("."),
                                   QStringLiteral(".."), QString(256, QLatin1Char('x'))}) {
            QVERIFY2(!nameProblem(bad).isEmpty(), qPrintable(bad));
        }
        QVERIFY(nameProblem(QStringLiteral("Relatório final.pdf")).isEmpty());
    }

    // --- Tema ----------------------------------------------------------------------

    void themeReadsAndReloads()
    {
        const QString path = m_dir + QStringLiteral("/theme.json");
        auto write = [&path](int format, const QString &cyan) {
            QJsonObject colors{{QStringLiteral("color.tint.cyan"), cyan}};
            QJsonObject object{{QStringLiteral("format"), format},     {QStringLiteral("colors"), colors},
                               {QStringLiteral("opacity"), QJsonObject{}}, {QStringLiteral("geometry"), QJsonObject{}},
                               {QStringLiteral("typography"), QJsonObject{}}, {QStringLiteral("glyphs"), QJsonObject{}}};
            QFile file(path + QStringLiteral(".novo"));
            QVERIFY(file.open(QIODevice::WriteOnly));
            file.write(QJsonDocument(object).toJson());
            file.close();
            // Troca atômica, como o instalador.
            QVERIFY(::rename(QFile::encodeName(file.fileName()).constData(), QFile::encodeName(path).constData()) == 0);
        };
        write(Theme::Format, QStringLiteral("#00FFFF"));
        Theme theme(path);
        QVERIFY(theme.isValid());
        QCOMPARE(theme.data().value(QStringLiteral("colors")).toMap().value(QStringLiteral("color.tint.cyan")).toString(), QStringLiteral("#00FFFF"));
        QSignalSpy changed(&theme, &Theme::changed);
        write(Theme::Format, QStringLiteral("#112233"));
        QTRY_COMPARE_WITH_TIMEOUT(theme.data().value(QStringLiteral("colors")).toMap().value(QStringLiteral("color.tint.cyan")).toString(),
                                  QStringLiteral("#112233"), Timeout);
        // Formato de outra versão: recusa e mantém o tema anterior.
        write(Theme::Format + 1, QStringLiteral("#445566"));
        QTRY_VERIFY_WITH_TIMEOUT(!theme.error().isEmpty(), Timeout);
        QCOMPARE(theme.data().value(QStringLiteral("colors")).toMap().value(QStringLiteral("color.tint.cyan")).toString(), QStringLiteral("#112233"));
        QString error;
        QVERIFY(Theme::read(m_dir + QStringLiteral("/sumiu.json"), &error).isEmpty() && !error.isEmpty());
    }

    // --- Contador ------------------------------------------------------------------

    void dirCounter()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/p/sub")));
        touch(m_dir + QStringLiteral("/p/a"));
        touch(m_dir + QStringLiteral("/p/.oculto"));
        const QString path = m_dir + QStringLiteral("/p");
        QCOMPARE(DirCounter::countNow(path, false), 2);
        QCOMPARE(DirCounter::countNow(path, true), 3);
        QCOMPARE(DirCounter::countNow(m_dir + QStringLiteral("/sumiu"), false), -1);

        DirCounter counter;
        QSignalSpy counted(&counter, &DirCounter::counted);
        QCOMPARE(counter.count(path, false), -1); // pedido em segundo plano
        QTRY_COMPARE_WITH_TIMEOUT(counted.size(), 1, Timeout);
        QCOMPARE(counter.count(path, false), 2);
        touch(m_dir + QStringLiteral("/p/b"));
        QCOMPARE(counter.count(path, false), 2); // cache até invalidar
        counter.invalidate(path);
        QCOMPARE(counter.count(path, false), -1);
        QTRY_COMPARE_WITH_TIMEOUT(counter.count(path, false), 3, Timeout);
    }

    // --- Modelo da pasta -----------------------------------------------------------

    void folderListsSortsAndFilters()
    {
        for (const char *dir : {"zeta", "Alfa", "Área"}) {
            QVERIFY(QDir(m_dir).mkdir(QString::fromUtf8(dir)));
        }
        for (const char *file : {"arq10.txt", "arq2.txt", "Música.flac", ".oculto"}) {
            touch(m_dir + QLatin1Char('/') + QString::fromUtf8(file), "1234");
        }
        touch(m_dir + QStringLiteral("/Alfa/x"));
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        // Pastas primeiro, ordem natural (2 antes de 10), acentos junto da letra.
        QCOMPARE(names(model), (QStringList{QStringLiteral("Alfa"), QStringLiteral("Área"), QStringLiteral("zeta"), QStringLiteral("arq2.txt"),
                                            QStringLiteral("arq10.txt"), QStringLiteral("Música.flac")}));
        QCOMPARE(model.count(), 6);
        const QModelIndex alfa = model.index(0, 0);
        QTRY_COMPARE_WITH_TIMEOUT(model.data(alfa, FolderModel::SubtitleRole).toString(), QStringLiteral("1 item"), Timeout);
        QCOMPARE(model.data(model.index(3, 0), FolderModel::SubtitleRole).toString(), QStringLiteral("4 B"));
        QCOMPARE(model.data(model.index(5, 0), FolderModel::GlyphRole).toString(), QStringLiteral("music"));
        QCOMPARE(model.data(alfa, FolderModel::IsDirRole).toBool(), true);

        model.setQuery(QStringLiteral("MUSICA"));
        QCOMPARE(names(model), QStringList{QStringLiteral("Música.flac")});
        model.setQuery(QString());
        model.setSort(QStringLiteral("name"));
        QVERIFY(model.sortDescending());
        QCOMPARE(model.nameAt(0), QStringLiteral("zeta"));
        model.setSort(QStringLiteral("size"));
        QCOMPARE(model.sortKey(), QStringLiteral("size"));
        QVERIFY(!model.sortDescending());

        model.setShowHidden(true);
        QTRY_VERIFY_WITH_TIMEOUT(names(model).contains(QStringLiteral(".oculto")), Timeout);
        model.setShowHidden(false);
        QTRY_VERIFY_WITH_TIMEOUT(!names(model).contains(QStringLiteral(".oculto")), Timeout);
    }

    void folderFollowsChangesOnDisk()
    {
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        QCOMPARE(model.count(), 0);
        touch(m_dir + QStringLiteral("/novo.txt"));
        QTRY_COMPARE_WITH_TIMEOUT(model.count(), 1, Timeout);
        QVERIFY(QFile::remove(m_dir + QStringLiteral("/novo.txt")));
        QTRY_COMPARE_WITH_TIMEOUT(model.count(), 0, Timeout);
    }

    void selectionAndDetails()
    {
        for (const char *file : {"a.txt", "b.txt", "c.txt", "d.txt"}) {
            touch(m_dir + QLatin1Char('/') + QLatin1String(file), "12345");
        }
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        QCOMPARE(model.details().value(QStringLiteral("subtitle")).toString(), QStringLiteral("4 itens visíveis"));
        model.select(0, QStringLiteral("single"));
        QCOMPARE(model.selectedCount(), 1);
        QCOMPARE(model.currentRow(), 0);
        QCOMPARE(model.data(model.index(0, 0), FolderModel::SelectedRole).toBool(), true);
        model.select(2, QStringLiteral("range"));
        QCOMPARE(model.selectedCount(), 3);
        model.select(1, QStringLiteral("toggle"));
        QCOMPARE(model.selectedCount(), 2);
        model.select(3, QStringLiteral("single"));
        QCOMPARE(model.statusText(), QStringLiteral("4 itens · 1 selecionado, 5 B"));
        QCOMPARE(model.details().value(QStringLiteral("title")).toString(), QStringLiteral("d.txt"));
        // Cada linha dos metadados é um par [rótulo, valor].
        const QVariantList one = model.details().value(QStringLiteral("rows")).toList();
        QVERIFY(one.size() >= 3);
        QCOMPARE(one[1].toList(), (QVariantList{QStringLiteral("Tamanho"), QStringLiteral("5 B")}));
        // A pasta do item, com ~ no lugar da pasta pessoal.
        const QVariantList local{QStringLiteral("Local"), QString(QLatin1Char('~') + m_dir.mid(m_home.size()))};
        QVERIFY(one.contains(QVariant(local)));
        QVERIFY(std::all_of(one.cbegin(), one.cend(), [](const QVariant &row) {
            return row.toList().size() == 2;
        }));
        model.selectAll();
        QCOMPARE(model.selectedCount(), 4);
        QCOMPARE(model.details().value(QStringLiteral("title")).toString(), QStringLiteral("4 itens selecionados"));
        QCOMPARE(model.details().value(QStringLiteral("rows")).toList(),
                 (QVariantList{QVariant(QVariantList{QStringLiteral("Arquivos"), QStringLiteral("4 (20 B)")})}));
        model.invertSelection();
        QCOMPARE(model.selectedCount(), 0);
        QCOMPARE(model.currentRow(), -1);
        QCOMPARE(model.findPrefix(QStringLiteral("C"), 0), 2);
        QCOMPARE(model.findPrefix(QStringLiteral("zz"), 0), -1);
    }

    void navigationHistory()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/um/dois")));
        FolderModel model;
        model.setPlaceLabel([this](const QUrl &url) {
            return url == QUrl::fromLocalFile(m_dir) ? QStringLiteral("Começo") : QString();
        });
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        QCOMPARE(model.title(), QStringLiteral("Começo"));
        QVERIFY(!model.canBack() && model.canUp());
        model.activate(0);
        waitListed(model);
        QCOMPARE(model.title(), QStringLiteral("um"));
        QVERIFY(model.canBack() && !model.canForward());
        model.back();
        waitListed(model);
        QVERIFY(model.canForward());
        // Voltar de uma subpasta seleciona a subpasta de onde se veio.
        model.forward();
        waitListed(model);
        model.up();
        waitListed(model);
        QTRY_COMPARE_WITH_TIMEOUT(model.selectedCount(), 1, Timeout);
        QCOMPARE(model.nameAt(model.currentRow()), QStringLiteral("um"));
        QVERIFY(!model.canForward());
    }

    void missingFolderReportsError()
    {
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir + QStringLiteral("/sumiu")));
        QTRY_VERIFY_WITH_TIMEOUT(!model.error().isEmpty(), Timeout);
        QVERIFY(!model.loading());
        QCOMPARE(model.count(), 0);
    }

    // --- Operações -----------------------------------------------------------------

    void createNeverOverwrites()
    {
        Operations ops;
        QSignalSpy created(&ops, &Operations::created);
        const QUrl folder = QUrl::fromLocalFile(m_dir);
        ops.newFolder(folder);
        QTRY_COMPARE_WITH_TIMEOUT(created.size(), 1, Timeout);
        ops.newFolder(folder);
        QTRY_COMPARE_WITH_TIMEOUT(created.size(), 2, Timeout);
        ops.newFile(folder);
        QTRY_COMPARE_WITH_TIMEOUT(created.size(), 3, Timeout);
        QVERIFY(QFileInfo(m_dir + QStringLiteral("/Nova pasta")).isDir());
        QVERIFY(QFileInfo(m_dir + QStringLiteral("/Nova pasta 2")).isDir());
        QVERIFY(QFileInfo(m_dir + QStringLiteral("/Novo arquivo.txt")).isFile());
        QCOMPARE(created.at(1).at(0).toUrl(), QUrl::fromLocalFile(m_dir + QStringLiteral("/Nova pasta 2")));
    }

    void renameRefusesExistingNames()
    {
        touch(m_dir + QStringLiteral("/a.txt"), "a");
        touch(m_dir + QStringLiteral("/b.txt"), "b");
        Operations ops;
        QSignalSpy messages(&ops, &Operations::message);
        QSignalSpy renamed(&ops, &Operations::renamed);
        const QUrl source = QUrl::fromLocalFile(m_dir + QStringLiteral("/a.txt"));
        ops.rename(source, QStringLiteral("b.txt"));
        QCOMPARE(messages.size(), 1);
        QVERIFY(messages.at(0).at(0).toString().contains(QStringLiteral("Já existe")));
        QVERIFY(messages.at(0).at(1).toBool());
        ops.rename(source, QStringLiteral("../fora.txt"));
        QCOMPARE(messages.size(), 2);
        ops.rename(source, QStringLiteral("c.txt"));
        QTRY_COMPARE_WITH_TIMEOUT(renamed.size(), 1, Timeout);
        QVERIFY(!QFile::exists(source.toLocalFile()));
        QFile result(m_dir + QStringLiteral("/c.txt"));
        QVERIFY(result.open(QIODevice::ReadOnly));
        QCOMPARE(result.readAll(), QByteArray("a"));
        QFile other(m_dir + QStringLiteral("/b.txt"));
        QVERIFY(other.open(QIODevice::ReadOnly));
        QCOMPARE(other.readAll(), QByteArray("b"));
    }

    void trashUndoRestoreAndEmpty()
    {
        const QString path = m_dir + QStringLiteral("/lixo.txt");
        touch(path, "x");
        Operations ops;
        QSignalSpy messages(&ops, &Operations::message);
        QSignalSpy undoChanged(&ops, &Operations::undoChanged);
        ops.trash({QUrl::fromLocalFile(path)});
        QTRY_VERIFY_WITH_TIMEOUT(!QFile::exists(path), Timeout);
        const QString trashFiles = m_home + QStringLiteral("/.local/share/Trash/files");
        QTRY_VERIFY_WITH_TIMEOUT(QFile::exists(trashFiles + QStringLiteral("/lixo.txt")), Timeout);
        // Desfazer (Ctrl+Z) devolve o arquivo, depois que o KIO registrar a ida para a lixeira
        // (o registro chega com o fim do job, depois do arquivo já ter saído).
        QTRY_VERIFY_WITH_TIMEOUT(!undoChanged.isEmpty(), Timeout);
        ops.undo();
        QTRY_VERIFY_WITH_TIMEOUT(QFile::exists(path), Timeout);
        // Lixeira de novo, e restaurar pela URL trash:/.
        ops.trash({QUrl::fromLocalFile(path)});
        QTRY_VERIFY_WITH_TIMEOUT(!QFile::exists(path), Timeout);
        FolderModel trash;
        trash.setUrl(QUrl(QStringLiteral("trash:/")));
        QTRY_COMPARE_WITH_TIMEOUT(trash.count(), 1, Timeout);
        QVERIFY(trash.data(trash.index(0, 0), FolderModel::SubtitleRole).toString().startsWith(QStringLiteral("De: ~/caso")));
        ops.restore({trash.urlAt(0)});
        QTRY_VERIFY_WITH_TIMEOUT(QFile::exists(path), Timeout);
        // Esvaziar apaga de vez.
        ops.trash({QUrl::fromLocalFile(path)});
        QTRY_COMPARE_WITH_TIMEOUT(trash.count(), 1, Timeout);
        ops.emptyTrash();
        QTRY_COMPARE_WITH_TIMEOUT(trash.count(), 0, Timeout);
        QVERIFY(!QFile::exists(path));
    }

    void clipboardCopyCutAndPaste()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/origem")));
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/destino")));
        const QString file = m_dir + QStringLiteral("/origem/f.txt");
        touch(file, "conteúdo");
        Operations ops;
        QVERIFY(!ops.canPaste() || QGuiApplication::clipboard()->mimeData()->hasUrls());
        ops.copy({QUrl::fromLocalFile(file)});
        QVERIFY(ops.canPaste());
        ops.paste(QUrl::fromLocalFile(m_dir + QStringLiteral("/destino")));
        QTRY_VERIFY_WITH_TIMEOUT(QFile::exists(m_dir + QStringLiteral("/destino/f.txt")), Timeout);
        QVERIFY(QFile::exists(file));
        // Recortar move; colar dentro de si mesmo é recusado.
        ops.cut({QUrl::fromLocalFile(m_dir + QStringLiteral("/origem"))});
        QSignalSpy messages(&ops, &Operations::message);
        ops.paste(QUrl::fromLocalFile(m_dir + QStringLiteral("/origem")));
        QCOMPARE(messages.size(), 1);
        QVERIFY(messages.at(0).at(0).toString().contains(QStringLiteral("dentro de si mesmo")));
        ops.paste(QUrl::fromLocalFile(m_dir + QStringLiteral("/destino")));
        QTRY_VERIFY_WITH_TIMEOUT(QFile::exists(m_dir + QStringLiteral("/destino/origem/f.txt")), Timeout);
        QTRY_VERIFY_WITH_TIMEOUT(!QFile::exists(file), Timeout);
    }

    void deletePermanently()
    {
        const QString path = m_dir + QStringLiteral("/apagar.txt");
        touch(path);
        Operations ops;
        ops.deletePermanently({QUrl::fromLocalFile(path)});
        QTRY_VERIFY_WITH_TIMEOUT(!QFile::exists(path), Timeout);
        QVERIFY(!QFile::exists(m_home + QStringLiteral("/.local/share/Trash/files/apagar.txt")));
    }

    // --- Fase 2: abas e painel dividido --------------------------------------------

    void tabsOpenCloseAndReopen()
    {
        for (const char *dir : {"a", "b", "c", "d"}) {
            QVERIFY(QDir(m_dir).mkdir(QLatin1String(dir)));
        }
        auto url = [this](const char *name) {
            return QUrl::fromLocalFile(m_dir + QLatin1Char('/') + QLatin1String(name));
        };
        TabModel tabs([](QObject *parent) {
            return new FolderModel(parent);
        });
        QSignalSpy last(&tabs, &TabModel::lastTabClosed);
        tabs.openTab(url("a"));
        tabs.openTab(url("b"));
        QCOMPARE(tabs.count(), 2);
        QCOMPARE(tabs.current(), 1);
        QCOMPARE(tabs.activeFolder()->url(), url("b"));
        // Aba em segundo plano entra logo depois da atual.
        tabs.setCurrent(0);
        tabs.openTab(url("c"), false);
        QCOMPARE(tabs.current(), 0);
        QCOMPARE(tabs.data(tabs.index(1), TabModel::TitleRole).toString(), QStringLiteral("c"));
        QCOMPARE(tabs.data(tabs.index(2), TabModel::TitleRole).toString(), QStringLiteral("b"));
        // Botão do meio / "Abrir em nova aba" de um painel.
        tabs.activeFolder()->openInNewTab(url("d"));
        QCOMPARE(tabs.count(), 4);
        QCOMPARE(tabs.data(tabs.index(1), TabModel::TitleRole).toString(), QStringLiteral("d"));
        QCOMPARE(tabs.current(), 0);

        tabs.moveTab(0, 2);
        QCOMPARE(tabs.current(), 2);
        QCOMPARE(tabs.activeFolder()->url(), url("a"));
        tabs.next();
        QCOMPARE(tabs.current(), 3);
        tabs.next();
        QCOMPARE(tabs.current(), 0); // dá a volta
        tabs.previous();
        QCOMPARE(tabs.current(), 3);

        tabs.closeTab(3);
        QCOMPARE(tabs.count(), 3);
        QCOMPARE(tabs.current(), 2);
        QVERIFY(tabs.canReopen());
        tabs.reopenClosed();
        QCOMPARE(tabs.count(), 4);
        QCOMPARE(tabs.activeFolder()->url(), url("b"));
        QVERIFY(!tabs.canReopen());
        while (tabs.count() > 1) {
            tabs.closeTab(0);
        }
        QCOMPARE(last.size(), 0);
        tabs.closeTab(0); // a última: a janela é que fecha
        QCOMPARE(last.size(), 1);
        QCOMPARE(tabs.count(), 1);
    }

    void splitPanes()
    {
        QVERIFY(QDir(m_dir).mkdir(QStringLiteral("a")));
        QVERIFY(QDir(m_dir).mkdir(QStringLiteral("b")));
        const QUrl a = QUrl::fromLocalFile(m_dir + QStringLiteral("/a"));
        const QUrl b = QUrl::fromLocalFile(m_dir + QStringLiteral("/b"));
        TabModel tabs([](QObject *parent) {
            return new FolderModel(parent);
        });
        tabs.openTab(a);
        FolderModel *first = tabs.activeFolder();
        QVERIFY(!tabs.split() && !tabs.otherFolder());
        tabs.toggleSplit();
        QVERIFY(tabs.split());
        FolderModel *second = tabs.activeFolder();
        QVERIFY(second != first);
        QCOMPARE(second->url(), a); // o lado novo abre a mesma pasta e fica ativo
        QCOMPARE(tabs.otherFolder(), first);
        QSignalSpy titles(&tabs, &QAbstractItemModel::dataChanged);
        second->setUrl(b);
        QVERIFY(!titles.isEmpty());
        QCOMPARE(tabs.data(tabs.index(0), TabModel::TitleRole).toString(), QStringLiteral("b"));
        QCOMPARE(tabs.folders().size(), 2);
        // Ativar o primeiro lado e fechar: fica o segundo, com a pasta dele.
        tabs.setActive(first);
        QCOMPARE(tabs.activeFolder(), first);
        tabs.toggleSplit();
        QVERIFY(!tabs.split());
        QCOMPARE(tabs.activeFolder(), second);
        QCOMPARE(tabs.activeFolder()->url(), b);
        // Aba fechada com dois lados volta com os dois.
        tabs.toggleSplit();
        tabs.openTab(a);
        tabs.closeTab(0);
        tabs.reopenClosed();
        QVERIFY(tabs.split());
        QCOMPARE(tabs.folders().size(), 3);
    }

    // --- Fase 2: Git -----------------------------------------------------------------

    void gitParse()
    {
        static const char raw[] = "## main...origin/main [ahead 1]\0 M README.md\0?? notas.txt\0A  src/novo.js\0 M src/app.js\0"
                                  "!! build/\0R  src/b.js\0src/a.js\0UU conflito.txt\0MM misto.txt\0";
        const QByteArray output(raw, sizeof(raw) - 1);
        GitStatus::Result root = GitStatus::parse(output, QString());
        QCOMPARE(root.branch, QStringLiteral("main"));
        QCOMPARE(root.states.value(QStringLiteral("README.md")), QStringLiteral("modified"));
        QCOMPARE(root.states.value(QStringLiteral("notas.txt")), QStringLiteral("untracked"));
        QCOMPARE(root.states.value(QStringLiteral("src")), QStringLiteral("modified")); // o mais grave de dentro
        QCOMPARE(root.states.value(QStringLiteral("build")), QStringLiteral("ignored"));
        QCOMPARE(root.states.value(QStringLiteral("conflito.txt")), QStringLiteral("conflict"));
        QCOMPARE(root.states.value(QStringLiteral("misto.txt")), QStringLiteral("modified"));
        // Exatamente estes: a linha com a origem do renomeado ("src/a.js") não vira item.
        QStringList keys = root.states.keys();
        keys.sort();
        QCOMPARE(keys, (QStringList{QStringLiteral("README.md"), QStringLiteral("build"), QStringLiteral("conflito.txt"), QStringLiteral("misto.txt"),
                                    QStringLiteral("notas.txt"), QStringLiteral("src")}));
        static const char renamed[] = " M a.txt\0R  novo.md\0antigo.md\0";
        QCOMPARE(GitStatus::parse(QByteArray(renamed, sizeof(renamed) - 1), QString()).states.size(), 2);
        GitStatus::Result sub = GitStatus::parse(output, QStringLiteral("src/"));
        QCOMPARE(sub.states.value(QStringLiteral("novo.js")), QStringLiteral("added"));
        QCOMPARE(sub.states.value(QStringLiteral("app.js")), QStringLiteral("modified"));
        QCOMPARE(sub.states.value(QStringLiteral("b.js")), QStringLiteral("staged"));
        QVERIFY(!sub.states.contains(QStringLiteral("a.js"))); // origem do renomeado, não é item
        QVERIFY(!sub.states.contains(QStringLiteral("README.md")));
        QCOMPARE(GitStatus::parse(QByteArrayLiteral("## No commits yet on dev\0"), QString()).branch, QStringLiteral("dev"));
    }

    void gitStatusInFolder()
    {
        if (QStandardPaths::findExecutable(QStringLiteral("git")).isEmpty()) {
            QFAIL("o git é necessário para este teste");
        }
        QVERIFY(git(m_dir, {QStringLiteral("init"), QStringLiteral("-q"), QStringLiteral("-b"), QStringLiteral("main")}));
        touch(m_dir + QStringLiteral("/README.md"), "a");
        QVERIFY(git(m_dir, {QStringLiteral("add"), QStringLiteral("-A")}));
        QVERIFY(git(m_dir, {QStringLiteral("commit"), QStringLiteral("-qm"), QStringLiteral("início")}));
        touch(m_dir + QStringLiteral("/README.md"), "b");
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        QTRY_COMPARE_WITH_TIMEOUT(model.branch(), QStringLiteral("main"), Timeout);
        const int row = model.rowForUrl(QUrl::fromLocalFile(m_dir + QStringLiteral("/README.md")));
        QTRY_COMPARE_WITH_TIMEOUT(model.data(model.index(row, 0), FolderModel::VcsRole).toString(), QStringLiteral("modified"), Timeout);
        // Arquivo novo na pasta: a leitura se refaz sozinha.
        touch(m_dir + QStringLiteral("/novo.txt"), "c");
        QTRY_VERIFY_WITH_TIMEOUT(model.rowForUrl(QUrl::fromLocalFile(m_dir + QStringLiteral("/novo.txt"))) >= 0, Timeout);
        QTRY_COMPARE_WITH_TIMEOUT(model.data(model.index(model.rowForUrl(QUrl::fromLocalFile(m_dir + QStringLiteral("/novo.txt"))), 0), FolderModel::VcsRole)
                                      .toString(),
                                  QStringLiteral("untracked"), Timeout);
        // Fora de um repositório: sem ramo e sem estado.
        model.setUrl(QUrl::fromLocalFile(m_home));
        waitListed(model);
        QTRY_COMPARE_WITH_TIMEOUT(model.branch(), QString(), Timeout);
    }

    // Um .git vindo de fora (um zip baixado) não pode rodar comandos só por a pasta ser aberta.
    void gitDoesNotRunRepositoryCommands_data()
    {
        QTest::addColumn<QString>("kind");
        QTest::newRow("fsmonitor") << QStringLiteral("fsmonitor");
        QTest::newRow("filtro") << QStringLiteral("filter");
    }

    void gitDoesNotRunRepositoryCommands()
    {
        QFETCH(QString, kind);
        const QString marker = m_home + QStringLiteral("/executou-") + kind;
        QVERIFY(git(m_dir, {QStringLiteral("init"), QStringLiteral("-q"), QStringLiteral("-b"), QStringLiteral("main")}));
        touch(m_dir + QStringLiteral("/a.txt"), "a");
        QVERIFY(git(m_dir, {QStringLiteral("add"), QStringLiteral("-A")}));
        QVERIFY(git(m_dir, {QStringLiteral("commit"), QStringLiteral("-qm"), QStringLiteral("início")}));
        const QString script = m_home + QStringLiteral("/hook.sh");
        // O filtro lê o conteúdo pela entrada e o devolve; o fsmonitor não recebe entrada.
        const QByteArray tail = kind == QLatin1String("filter") ? "cat\n" : "exit 0\n";
        touch(script, "#!/bin/sh\ntouch '" + marker.toUtf8() + "'\n" + tail);
        QFile::setPermissions(script, QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ExeOwner);
        if (kind == QLatin1String("fsmonitor")) {
            QVERIFY(git(m_dir, {QStringLiteral("config"), QStringLiteral("core.fsmonitor"), script}));
        } else {
            QVERIFY(git(m_dir, {QStringLiteral("config"), QStringLiteral("filter.mal.clean"), script}));
            touch(m_dir + QStringLiteral("/.gitattributes"), "* filter=mal\n");
        }
        // Mesmo tamanho, outra data: o git precisa ler o conteúdo (e passar pelo filtro).
        QTest::qWait(1100);
        touch(m_dir + QStringLiteral("/a.txt"), "b");
        // O ataque é real: um `git status` comum roda o comando.
        QProcess plain;
        plain.setWorkingDirectory(m_dir);
        plain.start(QStringLiteral("git"), {QStringLiteral("status"), QStringLiteral("--porcelain")});
        QVERIFY(plain.waitForFinished(20000));
        QVERIFY2(QFile::exists(marker), "a montagem do teste não executou o comando: o teste não provaria nada");
        QVERIFY(QFile::remove(marker));
        QTest::qWait(1100);
        touch(m_dir + QStringLiteral("/a.txt"), "c");

        GitStatus status;
        status.setFolder(m_dir);
        QTest::qWait(3000); // rev-parse, config e (se houvesse) status
        QVERIFY2(!QFile::exists(marker), "o Vitral executou um comando da configuração do repositório");
        QCOMPARE(status.branch(), QString());
        QVERIFY(status.findChildren<QProcess *>().isEmpty());
    }

    // --- Fase 2: endereço, busca e seleção ----------------------------------------

    void crumbsAndLocation()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/um/dois")));
        touch(m_dir + QStringLiteral("/um/arquivo.txt"));
        FolderModel model;
        model.setPlaceLabel([this](const QUrl &url) {
            return url == QUrl::fromLocalFile(m_home) ? QStringLiteral("Casa") : QString();
        });
        model.setUrl(QUrl::fromLocalFile(m_dir + QStringLiteral("/um/dois")));
        const QVariantList crumbs = model.crumbs();
        QStringList labels;
        for (const QVariant &crumb : crumbs) {
            labels.append(crumb.toMap().value(QStringLiteral("label")).toString());
        }
        QCOMPARE(labels, (QStringList{QStringLiteral("Casa"), QFileInfo(m_dir).fileName(), QStringLiteral("um"), QStringLiteral("dois")}));
        QCOMPARE(crumbs.first().toMap().value(QStringLiteral("place")).toBool(), true);
        QCOMPARE(crumbs.first().toMap().value(QStringLiteral("glyph")).toString(), QStringLiteral("home"));
        QCOMPARE(crumbs.at(2).toMap().value(QStringLiteral("url")).toUrl(), QUrl::fromLocalFile(m_dir + QStringLiteral("/um")));
        // Fora de um local conhecido, o caminho começa na raiz.
        model.setPlaceLabel({});
        QCOMPARE(model.crumbs().first().toMap().value(QStringLiteral("label")).toString(), QStringLiteral("Raiz"));

        model.openLocation(QStringLiteral(".."));
        QCOMPARE(model.url(), QUrl::fromLocalFile(m_dir + QStringLiteral("/um")));
        model.openLocation(QStringLiteral("  dois  "));
        QCOMPARE(model.url(), QUrl::fromLocalFile(m_dir + QStringLiteral("/um/dois")));
        model.openLocation(QStringLiteral("~"));
        QCOMPARE(model.url(), QUrl::fromLocalFile(m_home));
        model.openLocation(QStringLiteral("~/") + QFileInfo(m_dir).fileName() + QStringLiteral("/um/arquivo.txt"));
        QCOMPARE(model.url(), QUrl::fromLocalFile(m_dir + QStringLiteral("/um")));
        QTRY_COMPARE_WITH_TIMEOUT(model.selectedCount(), 1, Timeout);
        QCOMPARE(model.nameAt(model.currentRow()), QStringLiteral("arquivo.txt"));
        model.openLocation(QStringLiteral("sftp://exemplo.invalid/srv"));
        QCOMPARE(model.url(), QUrl(QStringLiteral("sftp://exemplo.invalid/srv")));
    }

    // Uma pasta com "#", "%", "&", "+" ou espaço no nome: a busca corre nela, e não na vizinha.
    void searchStaysInFoldersWithSpecialCharacters_data()
    {
        QTest::addColumn<QString>("folder");
        QTest::newRow("cerquilha") << QStringLiteral("x#y");
        QTest::newRow("porcento") << QStringLiteral("x%23y");
        QTest::newRow("e comercial") << QStringLiteral("x&url=x&search=y");
        QTest::newRow("mais e espaço") << QStringLiteral("x+ y");
    }

    void searchStaysInFoldersWithSpecialCharacters()
    {
        QFETCH(QString, folder);
        QVERIFY(QDir().mkpath(m_dir + QLatin1Char('/') + folder));
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/x")));
        touch(m_dir + QLatin1Char('/') + folder + QStringLiteral("/alvo-dentro.txt"));
        touch(m_dir + QStringLiteral("/x/alvo-fora.txt"));
        touch(m_dir + QStringLiteral("/alvo-acima.txt"));
        const QUrl root = QUrl::fromLocalFile(m_dir + QLatin1Char('/') + folder);
        FolderModel model;
        model.setUrl(root);
        waitListed(model);
        model.search(QStringLiteral("alvo"), false);
        QCOMPARE(model.searchRoot(), root);
        QCOMPARE(model.location(), root.toLocalFile());
        waitListed(model);
        QTRY_COMPARE_WITH_TIMEOUT(names(model), QStringList{QStringLiteral("alvo-dentro.txt")}, Timeout);
        QCOMPARE(model.urlAt(0), QUrl::fromLocalFile(root.toLocalFile() + QStringLiteral("/alvo-dentro.txt")));
        model.up();
        QCOMPARE(model.url(), root);
    }

    void searchInSubfolders()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/a/b")));
        touch(m_dir + QStringLiteral("/a/b/nota.txt"), "olá, uma agulha aqui");
        touch(m_dir + QStringLiteral("/a/Agulha.md"), "nada");
        touch(m_dir + QStringLiteral("/outro.txt"), "nada");
        FolderModel model;
        const QUrl root = QUrl::fromLocalFile(m_dir);
        model.setUrl(root);
        waitListed(model);
        model.search(QStringLiteral("agulha"), false);
        QVERIFY(model.isSearch());
        QCOMPARE(model.searchText(), QStringLiteral("agulha"));
        QCOMPARE(model.searchRoot(), root);
        QCOMPARE(model.title(), QStringLiteral("Busca: “agulha”"));
        QCOMPARE(model.location(), m_dir);
        waitListed(model);
        QTRY_COMPARE_WITH_TIMEOUT(names(model), QStringList{QStringLiteral("Agulha.md")}, Timeout);
        // Os resultados apontam para o arquivo real, e dizem onde estão.
        QCOMPARE(model.urlAt(0), QUrl::fromLocalFile(m_dir + QStringLiteral("/a/Agulha.md")));
        QCOMPARE(model.data(model.index(0, 0), FolderModel::SubtitleRole).toString(), QStringLiteral("Em: ~/") + QFileInfo(m_dir).fileName() + QStringLiteral("/a"));
        model.search(QStringLiteral("agulha"), true);
        QVERIFY(model.searchContent());
        waitListed(model);
        QTRY_COMPARE_WITH_TIMEOUT(names(model), QStringList{QStringLiteral("nota.txt")}, Timeout);
        // Refinar a busca não enche o histórico; voltar sai dela de uma vez.
        model.back();
        QCOMPARE(model.url(), root);
        model.search(QStringLiteral("agulha"), false);
        model.up();
        QCOMPARE(model.url(), root);
        model.search(QStringLiteral("agulha"), false);
        model.search(QStringLiteral("  "), false);
        QCOMPARE(model.url(), root);
    }

    void rubberBandSelection()
    {
        for (const char *file : {"a", "b", "c", "d", "e"}) {
            touch(m_dir + QLatin1Char('/') + QLatin1String(file));
        }
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        model.selectRows({1, 3, 99, -1}, false);
        QCOMPARE(model.selectedRows(), (QList<int>{1, 3}));
        model.selectRows({0}, true);
        QCOMPARE(model.selectedRows(), (QList<int>{0, 1, 3}));
        model.selectRows({4}, false);
        QCOMPARE(model.selectedRows(), QList<int>{4});
        QVERIFY(!model.isDirAt(4));
    }

    // --- Fase 2: renomear em lote ----------------------------------------------------

    void renameStems()
    {
        QCOMPARE(renameStem(QStringLiteral("x"), 0, QStringLiteral("number"), QStringLiteral("Foto ###"), {}, 7), QStringLiteral("Foto 007"));
        QCOMPARE(renameStem(QStringLiteral("x"), 5, QStringLiteral("number"), QStringLiteral("Foto ##"), {}, 98), QStringLiteral("Foto 103"));
        QCOMPARE(renameStem(QStringLiteral("x"), 1, QStringLiteral("number"), QStringLiteral("Viagem"), {}, 1), QStringLiteral("Viagem2"));
        QCOMPARE(renameStem(QStringLiteral("x"), 0, QStringLiteral("number"), QStringLiteral("#-a-#"), {}, 1), QStringLiteral("1-a-#"));
        QCOMPARE(renameStem(QStringLiteral("IMG_IMG"), 0, QStringLiteral("replace"), QStringLiteral("IMG"), QStringLiteral("Foto"), 0), QStringLiteral("Foto_Foto"));
        QCOMPARE(renameStem(QStringLiteral("abc"), 0, QStringLiteral("replace"), QString(), QStringLiteral("z"), 0), QStringLiteral("abc"));
        QCOMPARE(renameStem(QStringLiteral("éLAN vital"), 0, QStringLiteral("title"), {}, {}, 0), QStringLiteral("Élan Vital"));
        QCOMPARE(renameStem(QStringLiteral("Ação"), 0, QStringLiteral("upper"), {}, {}, 0), QStringLiteral("AÇÃO"));
        QCOMPARE(renameStem(QStringLiteral("AÇÃO"), 0, QStringLiteral("lower"), {}, {}, 0), QStringLiteral("ação"));
    }

    void batchRenameWithUndo()
    {
        const QStringList original{QStringLiteral("a.txt"), QStringLiteral("b.tar.gz"), QStringLiteral("c"), QStringLiteral("pasta.d")};
        QList<QUrl> urls;
        for (const QString &name : original) {
            const QString path = m_dir + QLatin1Char('/') + name;
            if (name == QLatin1String("pasta.d")) {
                QVERIFY(QDir().mkdir(path));
            } else {
                touch(path, name.toUtf8());
            }
            urls.append(QUrl::fromLocalFile(path));
        }
        const QVariantMap preview = Operations::batchPreview(urls, QStringLiteral("number"), QStringLiteral("Foto ##"), {}, 1);
        QCOMPARE(preview.value(QStringLiteral("error")).toString(), QString());
        const QStringList expected{QStringLiteral("Foto 01.txt"), QStringLiteral("Foto 02.tar.gz"), QStringLiteral("Foto 03"), QStringLiteral("Foto 04")};
        QCOMPARE(preview.value(QStringLiteral("names")).toStringList(), expected);

        Operations ops;
        ops.batchRename(urls, QStringLiteral("number"), QStringLiteral("Foto ##"), {}, 1);
        // O KIO dá os mesmos nomes que a prévia mostrou.
        for (const QString &name : expected) {
            QTRY_VERIFY2_WITH_TIMEOUT(QFileInfo::exists(m_dir + QLatin1Char('/') + name), qPrintable(name), Timeout);
        }
        QCOMPARE(readAll(m_dir + QStringLiteral("/Foto 02.tar.gz")), QByteArray("b.tar.gz"));
        QVERIFY(QFileInfo(m_dir + QStringLiteral("/Foto 04")).isDir());
        QTRY_VERIFY_WITH_TIMEOUT(ops.canUndo(), Timeout);
        ops.undo();
        for (const QString &name : original) {
            QTRY_VERIFY2_WITH_TIMEOUT(QFileInfo::exists(m_dir + QLatin1Char('/') + name), qPrintable(name), Timeout);
        }
    }

    void batchRenameRefusesCollisions()
    {
        touch(m_dir + QStringLiteral("/a.txt"));
        touch(m_dir + QStringLiteral("/b.txt"));
        touch(m_dir + QStringLiteral("/fora.txt"));
        const QList<QUrl> both{QUrl::fromLocalFile(m_dir + QStringLiteral("/a.txt")), QUrl::fromLocalFile(m_dir + QStringLiteral("/b.txt"))};
        // Os dois ficariam "z.txt" (nome livre na pasta).
        QVERIFY(Operations::batchPreview(both, QStringLiteral("replace"), QStringLiteral("a"), QStringLiteral("z"), 0)
                    .value(QStringLiteral("error"))
                    .toString()
                    .isEmpty());
        touch(m_dir + QStringLiteral("/Ab.txt"));
        touch(m_dir + QStringLiteral("/aB.txt"));
        const QList<QUrl> cases{QUrl::fromLocalFile(m_dir + QStringLiteral("/Ab.txt")), QUrl::fromLocalFile(m_dir + QStringLiteral("/aB.txt"))};
        QVERIFY(Operations::batchPreview(cases, QStringLiteral("lower"), {}, {}, 0)
                    .value(QStringLiteral("error"))
                    .toString()
                    .contains(QStringLiteral("Dois itens")));
        // "a.txt" -> "b.txt", nome atual do outro item da seleção.
        QVERIFY(Operations::batchPreview(both, QStringLiteral("replace"), QStringLiteral("a"), QStringLiteral("b"), 0)
                    .value(QStringLiteral("error"))
                    .toString()
                    .contains(QStringLiteral("nome atual de outro item")));
        // "a.txt" -> "fora.txt", que existe e não está na seleção.
        QVERIFY(Operations::batchPreview({both.first()}, QStringLiteral("replace"), QStringLiteral("a"), QStringLiteral("fora"), 0)
                    .value(QStringLiteral("error"))
                    .toString()
                    .contains(QStringLiteral("Já existe")));
        // Um item que fica com o próprio nome não colide consigo mesmo.
        QVERIFY(Operations::batchPreview(both, QStringLiteral("replace"), QStringLiteral("/"), QStringLiteral("x"), 0)
                    .value(QStringLiteral("error"))
                    .toString()
                    .isEmpty());
        QVERIFY(!Operations::batchPreview({both.first()}, QStringLiteral("replace"), QStringLiteral("a"), QStringLiteral("x/y"), 0)
                     .value(QStringLiteral("error"))
                     .toString()
                     .isEmpty());
        Operations ops;
        QSignalSpy messages(&ops, &Operations::message);
        ops.batchRename(both, QStringLiteral("replace"), QStringLiteral("a"), QStringLiteral("b"), 0);
        QCOMPARE(messages.size(), 1);
        QVERIFY(messages.first().at(1).toBool());
        QVERIFY(QFileInfo::exists(m_dir + QStringLiteral("/a.txt")));
    }

    // Shift+clique parte do item clicado antes, mesmo que a lista tenha mudado no meio.
    void rangeSelectionFollowsTheAnchorItem()
    {
        for (const char *name : {"b.txt", "c.txt", "d.txt", "e.txt"}) {
            touch(m_dir + QLatin1Char('/') + QLatin1String(name));
        }
        FolderModel model;
        model.setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(model);
        const auto url = [this](const char *name) {
            return QUrl::fromLocalFile(m_dir + QLatin1Char('/') + QLatin1String(name));
        };
        model.select(model.rowForUrl(url("c.txt")), QStringLiteral("single"));
        touch(m_dir + QStringLiteral("/a.txt")); // entra antes: "c.txt" desce uma linha
        QTRY_COMPARE_WITH_TIMEOUT(model.rowForUrl(url("c.txt")), 2, Timeout);
        model.select(model.rowForUrl(url("e.txt")), QStringLiteral("range"));
        QCOMPARE(model.selectedUrls(), (QList<QUrl>{url("c.txt"), url("d.txt"), url("e.txt")}));
        // A âncora sumiu (o arquivo foi apagado): Shift+clique vira um clique simples.
        QVERIFY(QFile::remove(m_dir + QStringLiteral("/c.txt")));
        QTRY_COMPARE_WITH_TIMEOUT(model.rowForUrl(url("c.txt")), -1, Timeout);
        model.select(model.rowForUrl(url("b.txt")), QStringLiteral("range"));
        QCOMPARE(model.selectedUrls(), QList<QUrl>{url("b.txt")});
    }

    // O menu de contexto pode ficar aberto enquanto a pasta muda: as ações valem para o item
    // clicado, não para a linha em que ele estava, e não quebram se a aba fechar.
    void contextMenuActsOnTheClickedItem()
    {
        touch(m_dir + QStringLiteral("/b.txt"));
        touch(m_dir + QStringLiteral("/c.txt"));
        Operations ops;
        auto *model = new FolderModel;
        model->setUrl(QUrl::fromLocalFile(m_dir));
        waitListed(*model);
        const QUrl clicked = QUrl::fromLocalFile(m_dir + QStringLiteral("/c.txt"));
        const int before = model->rowForUrl(clicked);
        QCOMPARE(before, 1);
        ops.contextMenu(model, before);
        QMenu *menu = nullptr;
        QTRY_VERIFY((menu = openMenu()) != nullptr);
        // Um arquivo novo entra antes: "c.txt" desce uma linha com o menu aberto.
        touch(m_dir + QStringLiteral("/a.txt"));
        QTRY_COMPARE_WITH_TIMEOUT(model->rowForUrl(clicked), 2, Timeout);
        QSignalSpy rename(&ops, &Operations::renameRequested);
        action(menu, QStringLiteral("Renomear"))->trigger();
        QCOMPARE(rename.size(), 1);
        QCOMPARE(rename.first().first().toInt(), 2);
        menu->close();

        // Menu da pasta aberto e a aba fechada: as ações não tocam no modelo apagado.
        ops.contextMenu(model, -1);
        QTRY_VERIFY((menu = openMenu()) != nullptr);
        delete model;
        action(menu, QStringLiteral("Selecionar tudo"))->trigger();
        action(menu, QStringLiteral("Mostrar ocultos"))->trigger();
        menu->close();
    }

    // O KIO renomeia um por vez: um nome novo que é o nome atual de outro item da seleção
    // abriria o diálogo "já existe", e "Sobrescrever" apagaria esse item.
    void batchRenameNeverOverwritesAnotherSelectedItem()
    {
        QList<QUrl> fotos;
        for (int i = 1; i <= 3; ++i) {
            const QString path = m_dir + QStringLiteral("/Foto %1.txt").arg(i);
            touch(path, QByteArray::number(i));
            fotos.append(QUrl::fromLocalFile(path));
        }
        // Renumerar a partir de 2: "Foto 1" viraria "Foto 2", que ainda existe.
        const QString shift = Operations::batchPreview(fotos, QStringLiteral("number"), QStringLiteral("Foto #"), {}, 2)
                                  .value(QStringLiteral("error"))
                                  .toString();
        QVERIFY2(shift.contains(QStringLiteral("nome atual de outro item")), qPrintable(shift));
        // Trocar dois nomes entre si.
        touch(m_dir + QStringLiteral("/x.txt"), "XXXX");
        touch(m_dir + QStringLiteral("/y.txt"), "YYYY");
        const QList<QUrl> pair{QUrl::fromLocalFile(m_dir + QStringLiteral("/x.txt")), QUrl::fromLocalFile(m_dir + QStringLiteral("/y.txt"))};
        // "x" -> "y" e "y" -> "y" (o segundo colide com o primeiro já na prévia; o primeiro, com y.txt).
        QVERIFY(!Operations::batchPreview(pair, QStringLiteral("replace"), QStringLiteral("x"), QStringLiteral("y"), 0)
                     .value(QStringLiteral("error"))
                     .toString()
                     .isEmpty());
        Operations ops;
        QSignalSpy messages(&ops, &Operations::message);
        ops.batchRename(fotos, QStringLiteral("number"), QStringLiteral("Foto #"), {}, 2);
        QCOMPARE(messages.size(), 1);
        QVERIFY(messages.first().at(1).toBool());
        // Nada foi renomeado nem perdido.
        QTest::qWait(300);
        for (int i = 1; i <= 3; ++i) {
            QCOMPARE(readAll(m_dir + QStringLiteral("/Foto %1.txt").arg(i)), QByteArray::number(i));
        }
        QCOMPARE(readAll(m_dir + QStringLiteral("/y.txt")), QByteArray("YYYY"));
    }

    // --- Fase 2: visualização rápida, vincular e soltar ------------------------------

    void readTextForPreview()
    {
        touch(m_dir + QStringLiteral("/texto.txt"), "olá\nmundo");
        QCOMPARE(Operations::readText(QUrl::fromLocalFile(m_dir + QStringLiteral("/texto.txt"))), QStringLiteral("olá\nmundo"));
        touch(m_dir + QStringLiteral("/binario.bin"), QByteArray("abc\0def", 7));
        QCOMPARE(Operations::readText(QUrl::fromLocalFile(m_dir + QStringLiteral("/binario.bin"))), QString());
        touch(m_dir + QStringLiteral("/latin1.txt"), QByteArray("ol\xe1"));
        QCOMPARE(Operations::readText(QUrl::fromLocalFile(m_dir + QStringLiteral("/latin1.txt"))), QString());
        // Corte no meio de "é" (2 bytes): recua para não quebrar o caractere.
        touch(m_dir + QStringLiteral("/longo.txt"), "aé" + QByteArray(10, 'x'));
        QCOMPARE(Operations::readText(QUrl::fromLocalFile(m_dir + QStringLiteral("/longo.txt")), 2), QStringLiteral("a\n…"));
        QCOMPARE(Operations::readText(QUrl::fromLocalFile(m_dir + QStringLiteral("/longo.txt")), 3), QStringLiteral("aé\n…"));
        QCOMPARE(Operations::readText(QUrl(QStringLiteral("sftp://exemplo.invalid/a.txt"))), QString());
        QCOMPARE(Operations::readText(QUrl::fromLocalFile(m_dir + QStringLiteral("/sumiu.txt"))), QString());
    }

    void fileManagerGroupsItems()
    {
        const auto groups = FileManagerService::groupByFolder({
            QStringLiteral("file:///x/a.txt"),
            QStringLiteral("file:///y/c"),
            QStringLiteral("file:///x/b/"),
            QStringLiteral("sem esquema"),
            QStringLiteral("file:///x/a.txt"),
        });
        QCOMPARE(groups.size(), 2);
        QCOMPARE(groups[0].first, QUrl(QStringLiteral("file:///x")));
        QCOMPARE(groups[0].second, (QList<QUrl>{QUrl(QStringLiteral("file:///x/a.txt")), QUrl(QStringLiteral("file:///x/b"))}));
        QCOMPARE(groups[1].first, QUrl(QStringLiteral("file:///y")));
        QCOMPARE(groups[1].second, (QList<QUrl>{QUrl(QStringLiteral("file:///y/c"))}));

        QCOMPARE(FileManagerService::urlFromArgument(QStringLiteral("docs"), QStringLiteral("/srv")), QUrl::fromLocalFile(QStringLiteral("/srv/docs")));
        QCOMPARE(FileManagerService::urlFromArgument(QStringLiteral("sftp://host/x"), QStringLiteral("/srv")), QUrl(QStringLiteral("sftp://host/x")));
    }

    void fileManagerShowsItems()
    {
        QVERIFY(QDir(m_dir).mkpath(QStringLiteral("um")));
        QVERIFY(QDir(m_dir).mkpath(QStringLiteral("dois")));
        for (const char *name : {"um/a.txt", "um/b.txt", "um/c.txt", "dois/d.txt"}) {
            touch(m_dir + QLatin1Char('/') + QLatin1String(name));
        }
        auto url = [this](const char *name) {
            return QUrl::fromLocalFile(m_dir + QLatin1Char('/') + QLatin1String(name));
        };
        TabModel tabs([](QObject *parent) {
            return new FolderModel(parent);
        });
        Operations operations;
        QStringList raised;
        FileManagerService service(&tabs, &operations, [&raised](const QString &token) {
            raised.append(token);
        });
        tabs.openTab(QUrl::fromLocalFile(m_home)); // a aba do modo --daemon
        service.setPlaceholder(true);

        service.ShowItems({url("um/a.txt").toString(), url("dois/d.txt").toString(), url("um/c.txt").toString()}, QStringLiteral("token-1"));
        QCOMPARE(raised, QStringList{QStringLiteral("token-1")});
        // A aba provisória saiu; uma aba por pasta, a última ativa.
        QCOMPARE(tabs.count(), 2);
        QCOMPARE(tabs.current(), 1);
        FolderModel *first = qobject_cast<FolderModel *>(tabs.data(tabs.index(0), TabModel::PrimaryRole).value<QObject *>());
        QVERIFY(first);
        QCOMPARE(first->url(), url("um"));
        QCOMPARE(tabs.activeFolder()->url(), url("dois"));
        QTRY_COMPARE(first->selectedUrls(), (QList<QUrl>{url("um/a.txt"), url("um/c.txt")}));
        QTRY_COMPARE(tabs.activeFolder()->selectedUrls(), QList<QUrl>{url("dois/d.txt")});

        // Depois do primeiro pedido, as abas que já existem ficam.
        service.ShowFolders({url("um").toString(), QStringLiteral("sem esquema")}, QString());
        QCOMPARE(tabs.count(), 3);
        QCOMPARE(tabs.activeFolder()->url(), url("um"));
        QCOMPARE(raised.size(), 2);
        service.ShowItems({url("um/b.txt").toString()}, QString());
        QCOMPARE(tabs.count(), 4);
        QTRY_COMPARE(tabs.activeFolder()->selectedUrls(), QList<QUrl>{url("um/b.txt")});
        // Numa pasta já listada, a seleção vale na hora, sem esperar outra listagem.
        QTRY_VERIFY(!tabs.activeFolder()->loading());
        QSignalSpy reveal(tabs.activeFolder(), &FolderModel::revealRequested);
        tabs.activeFolder()->showItems({url("um/c.txt"), url("um/a.txt")});
        QCOMPARE(tabs.activeFolder()->selectedUrls(), (QList<QUrl>{url("um/a.txt"), url("um/c.txt")}));
        // A visão rola até o primeiro selecionado.
        QCOMPARE(reveal.size(), 1);
        QCOMPARE(reveal.first().first().toInt(), tabs.activeFolder()->selectedRows().first());
        // Pedido vazio: só traz a janela.
        service.ShowFolders({}, QStringLiteral("token-2"));
        QCOMPARE(tabs.count(), 4);
        QCOMPARE(raised.last(), QStringLiteral("token-2"));
    }


    // Um primeiro pedido que não abre aba (lista vazia, entradas inválidas) mostra a janela; a
    // aba provisória vira uma aba comum, e um pedido seguinte não fecha as abas do usuário.
    void fileManagerKeepsUserTabsAfterAnEmptyFirstRequest()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/um")));
        touch(m_dir + QStringLiteral("/um/a.txt"));
        PlacesModel places;
        Operations operations;
        TabModel tabs([&places](QObject *parent) {
            return new FolderModel(parent);
        });
        QStringList raised;
        FileManagerService service(&tabs, &operations, [&raised](const QString &token) {
            raised.append(token);
        });
        tabs.openTab(QUrl::fromLocalFile(m_home));
        service.setPlaceholder(true);
        service.ShowFolders({QStringLiteral("sem esquema")}, QStringLiteral("t1"));
        QCOMPARE(raised.size(), 1);
        QCOMPARE(tabs.count(), 1);
        // O usuário abre e divide abas; o próximo pedido não fecha nenhuma delas.
        tabs.openTab(QUrl::fromLocalFile(m_dir));
        tabs.openTab(QUrl::fromLocalFile(m_dir + QStringLiteral("/um")));
        service.ShowItems({QUrl::fromLocalFile(m_dir + QStringLiteral("/um/a.txt")).toString()}, QStringLiteral("t2"));
        QCOMPARE(tabs.count(), 4);
        QCOMPARE(qobject_cast<FolderModel *>(tabs.data(tabs.index(0), TabModel::PrimaryRole).value<QObject *>())->url(), QUrl::fromLocalFile(m_home));
    }

    // "vitral foto.png" abre a pasta da foto com ela selecionada; pastas (e links para pastas)
    // abrem como pastas.
    void fileManagerOpensFileArgumentsInTheirFolder()
    {
        QVERIFY(QDir().mkpath(m_dir + QStringLiteral("/um")));
        touch(m_dir + QStringLiteral("/um/foto.png"));
        QVERIFY(QFile::link(m_dir + QStringLiteral("/um"), m_dir + QStringLiteral("/atalho")));
        Operations operations;
        TabModel tabs([](QObject *parent) {
            return new FolderModel(parent);
        });
        QStringList raised;
        FileManagerService service(&tabs, &operations, [&raised](const QString &token) {
            raised.append(token);
        });
        const QUrl photo = QUrl::fromLocalFile(m_dir + QStringLiteral("/um/foto.png"));
        service.openArguments({photo, QUrl::fromLocalFile(m_dir + QStringLiteral("/atalho")), QUrl()}, QStringLiteral("t"));
        QCOMPARE(raised, QStringList{QStringLiteral("t")});
        QCOMPARE(tabs.count(), 2);
        auto *first = qobject_cast<FolderModel *>(tabs.data(tabs.index(0), TabModel::PrimaryRole).value<QObject *>());
        QCOMPARE(first->url(), QUrl::fromLocalFile(m_dir + QStringLiteral("/um")));
        QTRY_COMPARE_WITH_TIMEOUT(first->selectedUrls(), QList<QUrl>{photo}, Timeout);
        QCOMPARE(tabs.activeFolder()->url(), QUrl::fromLocalFile(m_dir + QStringLiteral("/atalho")));
    }

    // Caminho absoluto sem esquema (alguns aplicativos mandam assim) é aceito como arquivo local.
    void fileManagerAcceptsAbsolutePaths()
    {
        QCOMPARE(FileManagerService::urlFromRequest(QStringLiteral("/tmp/x#y")), QUrl::fromLocalFile(QStringLiteral("/tmp/x#y")));
        QCOMPARE(FileManagerService::urlFromRequest(QStringLiteral("file:///tmp/a")), QUrl(QStringLiteral("file:///tmp/a")));
        QVERIFY(!FileManagerService::urlFromRequest(QStringLiteral("relativo/a")).isValid());
        const auto groups = FileManagerService::groupByFolder({QStringLiteral("/tmp/p/a.txt"), QStringLiteral("file:///tmp/p/b.txt")});
        QCOMPARE(groups.size(), 1);
        QCOMPARE(groups.first().second.size(), 2);
    }
    void linkAndDropToTrash()
    {
        touch(m_dir + QStringLiteral("/alvo.txt"), "conteúdo");
        QVERIFY(QDir(m_dir).mkdir(QStringLiteral("dentro")));
        Operations ops;
        ops.linkTo({QUrl::fromLocalFile(m_dir + QStringLiteral("/alvo.txt"))}, QUrl::fromLocalFile(m_dir + QStringLiteral("/dentro")));
        QTRY_VERIFY_WITH_TIMEOUT(QFileInfo(m_dir + QStringLiteral("/dentro/alvo.txt")).isSymLink(), Timeout);
        QCOMPARE(QFileInfo(m_dir + QStringLiteral("/dentro/alvo.txt")).symLinkTarget(), m_dir + QStringLiteral("/alvo.txt"));
        auto openMenus = [] {
            QList<QMenu *> menus;
            for (QWidget *widget : QApplication::topLevelWidgets()) {
                if (auto *menu = qobject_cast<QMenu *>(widget); menu && menu->isVisible()) {
                    menus.append(menu);
                }
            }
            return menus;
        };
        // Soltar sem modificador pergunta o que fazer; "Copiar aqui" copia.
        ops.drop({QUrl::fromLocalFile(m_dir + QStringLiteral("/alvo.txt"))}, QUrl::fromLocalFile(m_dir + QStringLiteral("/dentro")));
        QCOMPARE(openMenus().size(), 1);
        QMenu *menu = openMenus().first();
        QStringList choices;
        for (QAction *action : menu->actions()) {
            if (!action->isSeparator()) {
                choices.append(action->text());
            }
        }
        QCOMPARE(choices, (QStringList{QStringLiteral("Mover aqui"), QStringLiteral("Copiar aqui"), QStringLiteral("Vincular aqui"), QStringLiteral("Cancelar")}));
        QVERIFY(QFile::remove(m_dir + QStringLiteral("/dentro/alvo.txt"))); // o vínculo de antes
        menu->actions().at(1)->trigger();
        menu->close();
        QTRY_VERIFY_WITH_TIMEOUT(QFileInfo(m_dir + QStringLiteral("/dentro/alvo.txt")).isFile(), Timeout);
        QVERIFY(!QFileInfo(m_dir + QStringLiteral("/dentro/alvo.txt")).isSymLink());
        QVERIFY(QFileInfo::exists(m_dir + QStringLiteral("/alvo.txt")));
        // Soltar na própria pasta não faz nada (nem pergunta); na lixeira, manda para a lixeira.
        ops.drop({QUrl::fromLocalFile(m_dir + QStringLiteral("/alvo.txt"))}, QUrl::fromLocalFile(m_dir));
        QCOMPARE(openMenus().size(), 0);
        ops.drop({QUrl::fromLocalFile(m_dir + QStringLiteral("/alvo.txt"))}, QUrl(QStringLiteral("trash:/")));
        QTRY_VERIFY_WITH_TIMEOUT(!QFileInfo::exists(m_dir + QStringLiteral("/alvo.txt")), Timeout);
        QVERIFY(QFileInfo::exists(m_home + QStringLiteral("/.local/share/Trash/files/alvo.txt")));

        // Uma pasta solta nela mesma ou numa subpasta fica de fora; o resto da seleção segue.
        const QUrl dentro = QUrl::fromLocalFile(m_dir + QStringLiteral("/dentro"));
        const QUrl sub = QUrl::fromLocalFile(m_dir + QStringLiteral("/dentro/sub"));
        const QUrl other = QUrl::fromLocalFile(m_dir + QStringLiteral("/outro.txt"));
        QCOMPARE(Operations::dropSources({dentro, other}, dentro), QList<QUrl>{other});
        QCOMPARE(Operations::dropSources({dentro, other}, sub), QList<QUrl>{other});
        QCOMPARE(Operations::dropSources({sub, other}, dentro), (QList<QUrl>{sub, other}));
        QCOMPARE(Operations::dropSources({dentro}, QUrl::fromLocalFile(m_dir + QStringLiteral("/dentro2"))), QList<QUrl>{dentro});
        QSignalSpy said(&ops, &Operations::message);
        ops.drop({dentro}, sub);
        QCOMPARE(openMenus().size(), 0);
        QCOMPARE(said.size(), 1);
    }

    // --- Locais --------------------------------------------------------------------

    void placesMapGlyphsAndHideTrash()
    {
        QCOMPARE(PlacesModel::glyphFor(QStringLiteral("user-home")), QStringLiteral("home"));
        QCOMPARE(PlacesModel::glyphFor(QStringLiteral("folder-download")), QStringLiteral("download"));
        QCOMPARE(PlacesModel::glyphFor(QStringLiteral("drive-removable-media-usb")), QStringLiteral("drive"));
        QCOMPARE(PlacesModel::glyphFor(QStringLiteral("algo-desconhecido")), QStringLiteral("folder"));
        QCOMPARE(PlacesModel::tintFor(QStringLiteral("documents")), QStringLiteral("color.tint.orange"));
        PlacesModel places;
        QVERIFY(places.rowCount() > 0);
        bool home = false;
        for (int row = 0; row < places.rowCount(); ++row) {
            const QUrl url = places.data(places.index(row, 0), PlacesModel::UrlRole).toUrl();
            QVERIFY2(url.scheme() != QLatin1String("trash"), "a lixeira fica no rodapé, fora da lista");
            home = home || url == QUrl::fromLocalFile(m_home);
        }
        QVERIFY(home);
        QCOMPARE(places.labelFor(QUrl::fromLocalFile(m_home)), QStringLiteral("Pasta Pessoal"));
    }
};

QTEST_MAIN(TestVitral)
#include "test_vitral.moc"
