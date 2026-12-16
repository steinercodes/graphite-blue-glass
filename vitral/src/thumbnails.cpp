#include "thumbnails.h"

#include <KFileItem>
#include <KIO/PreviewJob>

#include <QCoreApplication>
#include <QImage>
#include <QPointer>

namespace
{
class ThumbnailResponse : public QQuickImageResponse
{
public:
    ThumbnailResponse(const QUrl &url, const QSize &size)
    {
        // A QML cria a resposta numa thread de carga e a apaga com deleteLater(), na thread do
        // objeto. Movida para a thread principal, onde rodam o job e os callbacks abaixo, ela
        // nunca é apagada no meio de um callback (o QPointer só protege na mesma thread).
        moveToThread(qApp->thread());
        // Jobs do KIO só rodam na thread principal; a QML pede a imagem de outra thread.
        QMetaObject::invokeMethod(qApp, [self = QPointer<ThumbnailResponse>(this), url, size] {
            if (!self) {
                return;
            }
            const KFileItem item(url);
            KIO::PreviewJob *job = KIO::filePreview(KFileItemList{item}, size);
            job->setScaleType(KIO::PreviewJob::ScaledAndCached);
            self->m_job = job;
            QObject::connect(job, &KIO::PreviewJob::gotPreview, job, [self](const KFileItem &, const QPixmap &pixmap) {
                if (self) {
                    self->m_image = pixmap.toImage();
                }
            });
            // Sem plugin para o tipo, ou o arquivo não abriu: não é erro do app. Devolve uma
            // imagem de 1 px, e a QML mostra o símbolo do tipo no lugar (Image.implicitWidth 1).
            QObject::connect(job, &KJob::finished, job, [self] {
                if (self) {
                    if (self->m_image.isNull()) {
                        self->m_image = QImage(1, 1, QImage::Format_ARGB32_Premultiplied);
                        self->m_image.fill(Qt::transparent);
                    }
                    Q_EMIT self->finished();
                }
            });
        });
    }

    QQuickTextureFactory *textureFactory() const override
    {
        return QQuickTextureFactory::textureFactoryForImage(m_image);
    }

    void cancel() override
    {
        QMetaObject::invokeMethod(qApp, [job = m_job] {
            if (job) {
                job->kill();
            }
        });
    }

private:
    QPointer<KIO::PreviewJob> m_job;
    QImage m_image;
};
} // namespace

QQuickImageResponse *ThumbnailProvider::requestImageResponse(const QString &id, const QSize &requestedSize)
{
    // id: "<mtime>/<url codificada>" (FolderModel::PreviewKeyRole).
    const QString encoded = id.section(QLatin1Char('/'), 1);
    const QUrl url(QUrl::fromPercentEncoding(encoded.toUtf8()));
    const QSize size = requestedSize.isValid() && !requestedSize.isEmpty() ? requestedSize : QSize(256, 256);
    return new ThumbnailResponse(url, size);
}
