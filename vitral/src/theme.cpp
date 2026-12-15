#include "theme.h"

#include <QFile>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>
#include <QStandardPaths>

Theme::Theme(const QString &path, QObject *parent)
    : QObject(parent)
    , m_path(path)
{
    // O instalador grava o tema por troca atômica (novo arquivo no lugar do antigo): vigia a
    // pasta também, porque o arquivo vigiado deixa de existir na troca.
    connect(&m_watcher, &QFileSystemWatcher::fileChanged, this, &Theme::reload);
    connect(&m_watcher, &QFileSystemWatcher::directoryChanged, this, &Theme::reload);
    m_watcher.addPath(QFileInfo(path).absolutePath());
    reload();
}

QString Theme::defaultPath()
{
    return QStandardPaths::locate(QStandardPaths::GenericDataLocation, QStringLiteral("vitral/theme.json"));
}

QVariantMap Theme::read(const QString &path, QString *error)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        *error = QStringLiteral("não foi possível ler o tema %1: %2").arg(path, file.errorString());
        return {};
    }
    QJsonParseError parse;
    const QJsonDocument document = QJsonDocument::fromJson(file.readAll(), &parse);
    if (parse.error != QJsonParseError::NoError || !document.isObject()) {
        *error = QStringLiteral("tema %1 inválido: %2").arg(path, parse.errorString());
        return {};
    }
    const QJsonObject object = document.object();
    if (object.value(QStringLiteral("format")).toInt() != Format) {
        *error = QStringLiteral("tema %1 tem formato %2; esta versão do Vitral lê o formato %3. Gere de novo com `make build`.")
                     .arg(path)
                     .arg(object.value(QStringLiteral("format")).toInt())
                     .arg(Format);
        return {};
    }
    for (const char *key : {"colors", "opacity", "geometry", "typography", "glyphs"}) {
        if (!object.value(QLatin1String(key)).isObject()) {
            *error = QStringLiteral("tema %1 sem a seção %2").arg(path, QLatin1String(key));
            return {};
        }
    }
    error->clear();
    return object.toVariantMap();
}

void Theme::reload()
{
    if (QFileInfo::exists(m_path) && !m_watcher.files().contains(m_path)) {
        m_watcher.addPath(m_path);
    }
    QString error;
    const QVariantMap data = read(m_path, &error);
    if (data.isEmpty()) {
        // Durante a troca atômica o arquivo some por um instante: mantém o tema anterior.
        if (m_data.isEmpty() || QFileInfo::exists(m_path)) {
            m_error = error;
            Q_EMIT changed();
        }
        return;
    }
    if (data == m_data && m_error.isEmpty()) {
        return;
    }
    m_data = data;
    m_error.clear();
    Q_EMIT changed();
}
