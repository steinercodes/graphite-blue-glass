#include "i18n.h"

#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonValue>
#include <QRegularExpression>

namespace Vitral
{
namespace
{
const QStringList supported = {QStringLiteral("pt"), QStringLiteral("en"), QStringLiteral("es"), QStringLiteral("it"), QStringLiteral("de")};

QHash<QString, QString> &catalog()
{
    static QHash<QString, QString> entries;
    return entries;
}

// Um texto entre aspas do .po, com os escapes do C (os mesmos do JSON que o gerador grava).
bool unquote(const QByteArray &line, QString *out)
{
    if (line.size() < 2 || !line.startsWith('"') || !line.endsWith('"')) {
        return false;
    }
    const QJsonDocument document = QJsonDocument::fromJson("[" + line + "]");
    if (!document.isArray() || document.array().size() != 1 || !document.array().first().isString()) {
        return false;
    }
    *out = document.array().first().toString();
    return true;
}
} // namespace

QString chooseLanguage(const QStringList &uiLanguages)
{
    static const QRegularExpression separator(QStringLiteral("[-_.@]"));
    for (const QString &candidate : uiLanguages) {
        const QString base = candidate.trimmed().section(separator, 0, 0).toLower();
        if (supported.contains(base)) {
            return base;
        }
    }
    return QStringLiteral("en");
}

QHash<QString, QString> parsePo(const QByteArray &data, QString *error)
{
    QHash<QString, QString> entries;
    QString msgid;
    QString msgstr;
    QString *current = nullptr;
    bool haveId = false;
    bool haveStr = false;
    int number = 0;
    auto fail = [&](const QString &message) {
        *error = QStringLiteral("linha %1: %2").arg(number).arg(message);
        return QHash<QString, QString>();
    };
    auto finish = [&]() {
        if (haveId && haveStr && !msgid.isEmpty() && !msgstr.isEmpty()) {
            entries.insert(msgid, msgstr);
        }
        msgid.clear();
        msgstr.clear();
        haveId = haveStr = false;
        current = nullptr;
    };
    for (const QByteArray &raw : data.split('\n')) {
        ++number;
        const QByteArray line = raw.trimmed();
        if (line.isEmpty()) {
            finish();
            continue;
        }
        if (line.startsWith('#')) {
            continue;
        }
        QString value;
        if (line.startsWith("msgid ")) {
            if (haveId || haveStr) {
                finish();
            }
            if (!unquote(line.mid(6).trimmed(), &value)) {
                return fail(QStringLiteral("msgid inválido"));
            }
            msgid = value;
            haveId = true;
            current = &msgid;
        } else if (line.startsWith("msgstr ")) {
            if (!haveId || haveStr || !unquote(line.mid(7).trimmed(), &value)) {
                return fail(QStringLiteral("msgstr inválido"));
            }
            msgstr = value;
            haveStr = true;
            current = &msgstr;
        } else if (line.startsWith('"') && current) {
            if (!unquote(line, &value)) {
                return fail(QStringLiteral("texto entre aspas inválido"));
            }
            current->append(value);
        } else {
            return fail(QStringLiteral("linha não reconhecida"));
        }
    }
    finish();
    error->clear();
    return entries;
}

bool loadLanguage(const QString &language, QString *error)
{
    catalog().clear();
    error->clear();
    if (language == QLatin1String("pt")) {
        return true;
    }
    QFile file(QStringLiteral(":/i18n/%1.po").arg(language));
    if (!file.open(QIODevice::ReadOnly)) {
        *error = QStringLiteral("catálogo %1 ausente no programa").arg(file.fileName());
        return false;
    }
    QString parseError;
    QHash<QString, QString> entries = parsePo(file.readAll(), &parseError);
    if (!parseError.isEmpty()) {
        *error = QStringLiteral("%1: %2").arg(file.fileName(), parseError);
        return false;
    }
    catalog() = std::move(entries);
    return true;
}

QString translate(const QString &text)
{
    return catalog().value(text, text);
}

} // namespace Vitral
