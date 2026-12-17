#pragma once

#include <QObject>
#include <QtQml/qqmlregistration.h>

#include <QWindow>

// Blur do KWin atrás da janela, na área arredondada (o mesmo do Vitral): só no Glass e se o
// efeito estiver carregado. Sem ele, a janela fica só translúcida. E trazer a janela para a frente
// quando outro pedido chega ao app já aberto (a barra abrindo uma página).
class WindowEffects : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

public:
    using QObject::QObject;

    Q_INVOKABLE bool blurAvailable() const;
    Q_INVOKABLE void setBlur(QWindow *window, bool enabled, int radius) const;
    // No Wayland, o KWin só dá o foco com o token de ativação de quem pediu (o `kstart` o passa ao
    // programa novo, que o repassa a esta janela); sem token, a janela pode só piscar na barra.
    Q_INVOKABLE void activate(QWindow *window, const QString &token) const;
};
