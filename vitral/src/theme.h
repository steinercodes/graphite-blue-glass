// Tema do Vitral: o JSON gerado pelo matiz (`[[apptheme]]`, build/<tema>/<modo>/vitral/theme.json).
// Recarrega sozinho quando o arquivo muda (o instalador troca o arquivo ao mudar de modo).
#pragma once

#include <QFileSystemWatcher>
#include <QObject>
#include <QVariantMap>

class Theme : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap data READ data NOTIFY changed)
    Q_PROPERTY(QString error READ error NOTIFY changed)

public:
    static constexpr int Format = 1; // matiz/apptheme.py FORMAT

    explicit Theme(const QString &path, QObject *parent = nullptr);

    QVariantMap data() const { return m_data; }
    QString error() const { return m_error; }
    bool isValid() const { return !m_data.isEmpty(); }
    QString path() const { return m_path; }

    // Onde procurar sem --theme: $XDG_DATA_HOME/vitral/theme.json e as pastas de dados do sistema.
    static QString defaultPath();

    // Lê e valida; vazio e `error` preenchido se o arquivo não servir. Mantém o tema anterior.
    static QVariantMap read(const QString &path, QString *error);

Q_SIGNALS:
    void changed();

private:
    void reload();

    QString m_path;
    QVariantMap m_data;
    QString m_error;
    QFileSystemWatcher m_watcher;
};
