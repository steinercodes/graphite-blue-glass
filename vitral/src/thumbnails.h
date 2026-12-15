// Miniaturas para a QML ("image://thumb/<url codificada>"), pelo KIO::PreviewJob: os mesmos
// plugins e o mesmo cache (~/.cache/thumbnails, padrão freedesktop) do Dolphin. Assíncrono:
// a grade não espera a miniatura; o ícone do tipo aparece até ela chegar.
#pragma once

#include <QQuickAsyncImageProvider>

class ThumbnailProvider : public QQuickAsyncImageProvider
{
public:
    QQuickImageResponse *requestImageResponse(const QString &id, const QSize &requestedSize) override;
};
