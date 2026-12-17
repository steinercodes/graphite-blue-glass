#include "windoweffects.h"

#include <KWindowEffects>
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
