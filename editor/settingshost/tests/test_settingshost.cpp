// Hospedeiro dos módulos do KDE (ADR 0020), fora da tela e com HOME próprio (isolated.sh):
// carrega um módulo de verdade do Plasma instalado, mostra a página dele e diz o erro de um
// módulo que não existe. Nada é gravado: o teste não chama save().
#include <QQmlComponent>
#include <QQmlEngine>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSignalSpy>
#include <QTest>

class TestSettingsHost : public QObject
{
    Q_OBJECT

private:
    QQmlEngine *m_engine = nullptr;
    QQuickWindow *m_window = nullptr;

    QQuickItem *create(const QByteArray &body)
    {
        QQmlComponent component(m_engine);
        component.setData("import QtQuick\nimport org.graphiteblue.settings\n" + body, QUrl(QStringLiteral("memory:test.qml")));
        // Na primeira vez, o plugin do módulo carrega sem bloquear.
        if (!QTest::qWaitFor([&component] { return !component.isLoading(); }, 5000)) {
            qWarning("o componente não terminou de carregar");
            return nullptr;
        }
        QObject *object = component.create();
        if (object == nullptr) {
            qWarning() << component.errors();
            return nullptr;
        }
        auto *item = qobject_cast<QQuickItem *>(object);
        item->setParentItem(m_window->contentItem());
        return item;
    }

private Q_SLOTS:
    void initTestCase()
    {
        m_engine = new QQmlEngine(this);
        m_engine->addImportPath(QStringLiteral(SETTINGS_QML_DIR));
        m_window = new QQuickWindow;
        m_window->resize(900, 640);
    }

    void cleanupTestCase()
    {
        delete m_window;
    }

    void loadsAModuleOfThePlasma()
    {
        QQuickItem *item = create("KcmHost { width: 900; height: 640; module: \"plasma/kcms/systemsettings/kcm_kwin_virtualdesktops\" }");
        QVERIFY(item != nullptr);
        QCOMPARE(item->property("failure").toInt(), 0);
        QCOMPARE(item->property("error").toString(), QString());
        QVERIFY(item->property("ready").toBool());
        QVERIFY(!item->property("name").toString().isEmpty());
        QCOMPARE(item->property("depth").toInt(), 1);
        QCOMPARE(item->property("needsSave").toBool(), false);
        // A página do módulo vira filha do item, do tamanho dele.
        const QList<QQuickItem *> children = item->childItems();
        QCOMPARE(children.size(), 1);
        QCOMPARE(children.first()->size(), QSizeF(900, 640));
        item->setSize({700, 500});
        QCOMPARE(children.first()->size(), QSizeF(700, 500));
        delete item;
    }

    void switchesModules()
    {
        QQuickItem *item = create("KcmHost { width: 600; height: 400; module: \"plasma/kcms/systemsettings/kcm_kwin_virtualdesktops\" }");
        QVERIFY(item != nullptr);
        QSignalSpy ready(item, SIGNAL(readyChanged()));
        item->setProperty("module", QStringLiteral("plasma/kcms/systemsettings/kcm_colors"));
        QVERIFY(ready.count() >= 1);
        QVERIFY(item->property("ready").toBool());
        // Só a página do módulo novo fica no item.
        QCOMPARE(item->childItems().size(), 1);
        delete item;
    }

    void saysWhyAModuleDidNotLoad()
    {
        QQuickItem *item = create("KcmHost { module: \"plasma/kcms/systemsettings/kcm_nao_existe\" }");
        QVERIFY(item != nullptr);
        QVERIFY(!item->property("ready").toBool());
        QCOMPARE(item->property("failure").toInt(), 1); // KcmHost::NotFound
        QCOMPARE(item->property("error").toString(), QStringLiteral("plasma/kcms/systemsettings/kcm_nao_existe"));
        delete item;
    }
};

QTEST_MAIN(TestSettingsHost)
#include "test_settingshost.moc"
