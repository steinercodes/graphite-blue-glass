// Testes do Vitral (QtTest). Rodam com HOME e XDG_*_HOME numa pasta temporária, definidos
// aqui antes de qualquer uso do KIO: os workers (file:, trash:) herdam o ambiente, então
// lixeira, locais e cache ficam na pasta do teste, nunca no perfil do usuário.
#include "dircounter.h"
#include "foldermodel.h"
#include "operations.h"
#include "placesmodel.h"
#include "text.h"
#include "theme.h"

#include <QClipboard>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMimeData>
#include <QSignalSpy>
#include <QStandardPaths>
#include <QTemporaryDir>
#include <QTest>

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
        model.selectAll();
        QCOMPARE(model.selectedCount(), 4);
        QCOMPARE(model.details().value(QStringLiteral("title")).toString(), QStringLiteral("4 itens selecionados"));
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
        ops.trash({QUrl::fromLocalFile(path)});
        QTRY_VERIFY_WITH_TIMEOUT(!QFile::exists(path), Timeout);
        const QString trashFiles = m_home + QStringLiteral("/.local/share/Trash/files");
        QTRY_VERIFY_WITH_TIMEOUT(QFile::exists(trashFiles + QStringLiteral("/lixo.txt")), Timeout);
        // Desfazer (Ctrl+Z) devolve o arquivo.
        QTRY_VERIFY_WITH_TIMEOUT(ops.canUndo(), Timeout);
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
