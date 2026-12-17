#pragma once

#include <QPointer>
#include <QQuickItem>
#include <QtQml/qqmlregistration.h>

class KQuickConfigModule;

// Um módulo do KDE (KCM em QML) dentro de uma página do app (ADR 0020). `module` é o caminho do
// plugin a partir da pasta de plugins do Qt ("plasma/kcms/systemsettings/kcm_colors"). A página
// mostrada é a atual do módulo: a principal ou uma que ele abriu por cima (`back()` volta).
// Um módulo que não carrega diz por quê em `failure` (o texto, traduzido, fica com a QML) e o
// detalhe em `error` (o caminho do plugin ou a mensagem do KDE); nada é gravado sem `save()`.
class KcmHost : public QQuickItem
{
    Q_OBJECT
    QML_ELEMENT
    Q_PROPERTY(QString module READ module WRITE setModule NOTIFY moduleChanged)
    Q_PROPERTY(Failure failure READ failure NOTIFY errorChanged)
    Q_PROPERTY(QString error READ error NOTIFY errorChanged)
    Q_PROPERTY(bool ready READ ready NOTIFY readyChanged)
    Q_PROPERTY(QString name READ name NOTIFY readyChanged)
    Q_PROPERTY(bool needsSave READ needsSave NOTIFY stateChanged)
    Q_PROPERTY(bool representsDefaults READ representsDefaults NOTIFY stateChanged)
    Q_PROPERTY(bool canApply READ canApply NOTIFY stateChanged)
    Q_PROPERTY(bool canDefault READ canDefault NOTIFY stateChanged)
    Q_PROPERTY(bool needsAuthorization READ needsAuthorization NOTIFY stateChanged)
    Q_PROPERTY(int depth READ depth NOTIFY pagesChanged)
    Q_PROPERTY(int currentIndex READ currentIndex NOTIFY pagesChanged)

public:
    enum Failure { None, NotFound, NoEngine, LoadFailed };
    Q_ENUM(Failure)

    explicit KcmHost(QQuickItem *parent = nullptr);
    ~KcmHost() override;

    QString module() const;
    void setModule(const QString &module);
    Failure failure() const;
    QString error() const;
    bool ready() const;
    QString name() const;
    bool needsSave() const;
    bool representsDefaults() const;
    bool canApply() const;
    bool canDefault() const;
    bool needsAuthorization() const;
    int depth() const;
    int currentIndex() const;

    Q_INVOKABLE void save();
    Q_INVOKABLE void load();
    Q_INVOKABLE void defaults();
    Q_INVOKABLE void back();

Q_SIGNALS:
    void moduleChanged();
    void errorChanged();
    void readyChanged();
    void stateChanged();
    void pagesChanged();

protected:
    void geometryChange(const QRectF &newGeometry, const QRectF &oldGeometry) override;
    void componentComplete() override;

private:
    void unload();
    void open();
    void fail(Failure failure, const QString &detail);
    void showCurrentPage();
    QQuickItem *page(int index) const;

    QString m_module;
    Failure m_failure = None;
    QString m_error;
    QPointer<KQuickConfigModule> m_kcm;
};
