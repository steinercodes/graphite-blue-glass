#include "windoweffects.h"

#include <KWindowEffects>
#include <KWindowSystem>
#include <QPainterPath>
#include <QRegion>
#include <QWindow>

bool WindowEffects::blurAvailable() const
{
    return KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind);
}

void WindowEffects::setBlur(QWindow *window, bool enabled, int radius) const
{
    if (window == nullptr) {
        return;
    }
    QPainterPath outline;
    outline.addRoundedRect(QRectF(0, 0, window->width(), window->height()), radius, radius);
    KWindowEffects::enableBlurBehind(window, enabled && blurAvailable(), QRegion(outline.toFillPolygon().toPolygon()));
}

void WindowEffects::activate(QWindow *window, const QString &token) const
{
    if (window == nullptr) {
        return;
    }
    if (window->visibility() == QWindow::Minimized) {
        window->showNormal();
    }
    if (!token.isEmpty()) {
        KWindowSystem::setCurrentXdgActivationToken(token);
    }
    KWindowSystem::activateWindow(window);
}
