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
            QObject::connect(job, &KIO::PreviewJob::failed, job, [self](const KFileItem &) {
                if (self) {
                    self->m_error = QStringLiteral("sem miniatura");
                }
            });
            QObject::connect(job, &KJob::finished, job, [self] {
                if (self) {
                    if (self->m_image.isNull() && self->m_error.isEmpty()) {
                        self->m_error = QStringLiteral("sem miniatura");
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

    QString errorString() const override
    {
        return m_error;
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
    QString m_error;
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
