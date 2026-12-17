#include "kcmhost.h"

#include <KPluginMetaData>
#include <KQuickConfigModule>
#include <KQuickConfigModuleLoader>
#include <QQmlEngine>

KcmHost::KcmHost(QQuickItem *parent)
    : QQuickItem(parent)
{
    setClip(true);
}

KcmHost::~KcmHost()
{
    unload();
}

QString KcmHost::module() const
{
    return m_module;
}

void KcmHost::setModule(const QString &module)
{
    if (module == m_module) {
        return;
    }
    m_module = module;
    unload();
    // Antes de completar, a QML ainda não deu o motor ao item: `componentComplete` abre.
    if (isComponentComplete()) {
        open();
    }
    Q_EMIT moduleChanged();
}

void KcmHost::componentComplete()
{
    QQuickItem::componentComplete();
    open();
}

void KcmHost::unload()
{
    if (m_kcm) {
        // As páginas são do módulo: saem com ele, e não ficam penduradas neste item.
        for (int index = 0; index < m_kcm->depth(); ++index) {
            if (QQuickItem *item = page(index)) {
                item->setParentItem(nullptr);
                item->setVisible(false);
            }
        }
        delete m_kcm.data();
    }
    if (m_failure != None) {
        m_failure = None;
        m_error.clear();
        Q_EMIT errorChanged();
    }
    Q_EMIT readyChanged();
    Q_EMIT stateChanged();
    Q_EMIT pagesChanged();
}

void KcmHost::fail(Failure failure, const QString &detail)
{
    m_failure = failure;
    m_error = detail;
    Q_EMIT errorChanged();
}

void KcmHost::open()
{
    if (m_module.isEmpty()) {
        return;
    }
    const KPluginMetaData metaData(m_module);
    if (!metaData.isValid()) {
        fail(NotFound, m_module);
        return;
    }
    QQmlEngine *engine = qmlEngine(this);
    if (engine == nullptr) {
        fail(NoEngine, m_module);
        return;
    }
    // O motor é da janela do app: o ponteiro compartilhado não o apaga.
    const std::shared_ptr<QQmlEngine> shared(engine, [](QQmlEngine *) {});
    const auto result = KQuickConfigModuleLoader::loadModule(metaData, this, {}, shared);
    if (!result) {
        fail(LoadFailed, result.errorString);
        return;
    }
    m_kcm = result.plugin;
    connect(m_kcm, &KAbstractConfigModule::needsSaveChanged, this, &KcmHost::stateChanged);
    connect(m_kcm, &KAbstractConfigModule::representsDefaultsChanged, this, &KcmHost::stateChanged);
    connect(m_kcm, &KAbstractConfigModule::buttonsChanged, this, &KcmHost::stateChanged);
    connect(m_kcm, &KAbstractConfigModule::authActionNameChanged, this, &KcmHost::stateChanged);
    connect(m_kcm, &KQuickConfigModule::depthChanged, this, &KcmHost::showCurrentPage);
    connect(m_kcm, &KQuickConfigModule::currentIndexChanged, this, &KcmHost::showCurrentPage);
    connect(m_kcm, &KQuickConfigModule::pagePushed, this, &KcmHost::showCurrentPage);
    connect(m_kcm, &KQuickConfigModule::pageRemoved, this, &KcmHost::showCurrentPage);
    // A página antes do load(), como o KCModuleQml do KCMUtils: módulos que adiam a criação da
    // interface (setInitializationDelayed) só a terminam quando ela é pedida.
    if (m_kcm->mainUi() == nullptr) {
        fail(LoadFailed, m_kcm->errorString());
        delete m_kcm.data();
        return;
    }
    m_kcm->load();
    showCurrentPage();
    Q_EMIT readyChanged();
    Q_EMIT stateChanged();
}

QQuickItem *KcmHost::page(int index) const
{
    if (!m_kcm) {
        return nullptr;
    }
    return index == 0 ? m_kcm->mainUi() : m_kcm->subPage(index - 1);
}

void KcmHost::showCurrentPage()
{
    if (!m_kcm) {
        return;
    }
    const int current = qBound(0, m_kcm->currentIndex(), m_kcm->depth() - 1);
    for (int index = 0; index < m_kcm->depth(); ++index) {
        QQuickItem *item = page(index);
        if (item == nullptr) {
            continue;
        }
        item->setParentItem(this);
        item->setVisible(index == current);
        item->setPosition({0, 0});
        item->setSize(size());
    }
    Q_EMIT pagesChanged();
}

void KcmHost::geometryChange(const QRectF &newGeometry, const QRectF &oldGeometry)
{
    QQuickItem::geometryChange(newGeometry, oldGeometry);
    if (m_kcm) {
        for (int index = 0; index < m_kcm->depth(); ++index) {
            if (QQuickItem *item = page(index)) {
                item->setSize(newGeometry.size());
            }
        }
    }
}

KcmHost::Failure KcmHost::failure() const
{
    return m_failure;
}

QString KcmHost::error() const
{
    return m_error;
}

bool KcmHost::ready() const
{
    return m_kcm && m_kcm->mainUi() != nullptr;
}

QString KcmHost::name() const
{
    return m_kcm ? m_kcm->metaData().name() : QString();
}

bool KcmHost::needsSave() const
{
    return m_kcm && m_kcm->needsSave();
}

bool KcmHost::representsDefaults() const
{
    return m_kcm && m_kcm->representsDefaults();
}

bool KcmHost::canApply() const
{
    return m_kcm && m_kcm->buttons().testFlag(KAbstractConfigModule::Apply);
}

bool KcmHost::canDefault() const
{
    return m_kcm && m_kcm->buttons().testFlag(KAbstractConfigModule::Default);
}

bool KcmHost::needsAuthorization() const
{
    return m_kcm && m_kcm->needsAuthorization();
}

int KcmHost::depth() const
{
    return m_kcm ? m_kcm->depth() : 0;
}

int KcmHost::currentIndex() const
{
    return m_kcm ? m_kcm->currentIndex() : 0;
}

void KcmHost::save()
{
    if (m_kcm) {
        m_kcm->save();
    }
}

void KcmHost::load()
{
    if (m_kcm) {
        m_kcm->load();
    }
}

void KcmHost::defaults()
{
    if (m_kcm) {
        m_kcm->defaults();
    }
}

void KcmHost::back()
{
    if (m_kcm && m_kcm->depth() > 1) {
        m_kcm->pop();
    }
}
