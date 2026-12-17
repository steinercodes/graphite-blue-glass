#pragma once

#include <QObject>
#include <QtQml/qqmlregistration.h>

#include <QWindow>

// Blur do KWin atrás da janela, na área arredondada (o mesmo do Vitral): só no Glass e se o
// efeito estiver carregado. Sem ele, a janela fica só translúcida.
class WindowEffects : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

public:
    using QObject::QObject;

    Q_INVOKABLE bool blurAvailable() const;
    Q_INVOKABLE void setBlur(QWindow *window, bool enabled, int radius) const;
};
