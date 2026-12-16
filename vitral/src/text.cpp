#include "text.h"

#include "i18n.h"

#include <QFileInfo>
#include <QLocale>
#include <QSet>

namespace Vitral
{

namespace
{
const QSet<QString> scriptSuffixes{QStringLiteral("sh"), QStringLiteral("bash"), QStringLiteral("zsh"), QStringLiteral("fish")};
const QSet<QString> codeSuffixes{QStringLiteral("py"),   QStringLiteral("js"),   QStringLiteral("ts"),   QStringLiteral("c"),
                                 QStringLiteral("h"),    QStringLiteral("cpp"),  QStringLiteral("hpp"),  QStringLiteral("rs"),
                                 QStringLiteral("go"),   QStringLiteral("java"), QStringLiteral("qml"),  QStringLiteral("toml"),
                                 QStringLiteral("json"), QStringLiteral("yaml"), QStringLiteral("yml"),  QStringLiteral("css"),
                                 QStringLiteral("html"), QStringLiteral("xml"),  QStringLiteral("cmake"), QStringLiteral("kt")};

Kind make(const QString &id)
{
    // Símbolo, cor e rótulo de cada tipo. Os símbolos existem em src/icons/places.toml. O rótulo
    // é traduzido na hora (no idioma carregado), por isso é uma função.
    struct Row {
        const char *id, *glyph, *tint;
        QString (*label)();
    };
    static const Row rows[] = {
        {"folder", "folder", "color.tint.cyan", [] { return T("Pasta"); }},
        {"text", "documents", "color.tint.orange", [] { return T("Documento"); }},
        {"image", "pictures", "color.tint.pink", [] { return T("Imagem"); }},
        {"audio", "music", "color.tint.green", [] { return T("Áudio"); }},
        {"video", "videos", "color.tint.red", [] { return T("Vídeo"); }},
        {"archive", "archive", "color.tint.yellow", [] { return T("Arquivo compactado"); }},
        {"code", "code", "color.tint.green", [] { return T("Código-fonte"); }},
        {"script", "terminal", "color.tint.violet", [] { return T("Script"); }},
        {"file", "file", "color.text.secondary", [] { return T("Arquivo"); }},
    };
    for (const Row &row : rows) {
        if (id == QLatin1String(row.id)) {
            return {QString::fromLatin1(row.id), QString::fromLatin1(row.glyph), QString::fromLatin1(row.tint), row.label()};
        }
    }
    Q_UNREACHABLE();
}
} // namespace

Kind kindOf(const QString &name, const QString &mimeType, bool isDir)
{
    if (isDir) {
        return make(QStringLiteral("folder"));
    }
    const QString suffix = QFileInfo(name).suffix().toLower();
    if (scriptSuffixes.contains(suffix) || mimeType == QLatin1String("application/x-shellscript")) {
        return make(QStringLiteral("script"));
    }
    if (codeSuffixes.contains(suffix)) {
        return make(QStringLiteral("code"));
    }
    const QString major = mimeType.section(QLatin1Char('/'), 0, 0);
    if (major == QLatin1String("image") || major == QLatin1String("audio") || major == QLatin1String("video")) {
        return make(major);
    }
    static const QSet<QString> archives{QStringLiteral("application/zip"),         QStringLiteral("application/x-tar"),
                                        QStringLiteral("application/x-compressed-tar"), QStringLiteral("application/x-xz-compressed-tar"),
                                        QStringLiteral("application/zstd"),        QStringLiteral("application/x-zstd-compressed-tar"),
                                        QStringLiteral("application/x-7z-compressed"), QStringLiteral("application/vnd.rar"),
                                        QStringLiteral("application/gzip"),        QStringLiteral("application/x-bzip2"),
                                        QStringLiteral("application/x-bzip2-compressed-tar"), QStringLiteral("application/x-xz")};
    if (archives.contains(mimeType)) {
        return make(QStringLiteral("archive"));
    }
    if (major == QLatin1String("text") || mimeType == QLatin1String("application/pdf")
        || mimeType.startsWith(QLatin1String("application/vnd.oasis.opendocument"))
        || mimeType.startsWith(QLatin1String("application/vnd.openxmlformats-officedocument"))
        || mimeType == QLatin1String("application/msword")) {
        return make(QStringLiteral("text"));
    }
    return make(QStringLiteral("file"));
}

QString fold(const QString &text)
{
    const QString decomposed = text.toCaseFolded().normalized(QString::NormalizationForm_KD);
    QString result;
    result.reserve(decomposed.size());
    for (const QChar c : decomposed) {
        if (c.category() != QChar::Mark_NonSpacing) {
            result.append(c);
        }
    }
    return result;
}

bool matches(const QString &name, const QString &query)
{
    const QString folded = fold(name);
    const QStringList words = fold(query).split(QLatin1Char(' '), Qt::SkipEmptyParts);
    for (const QString &word : words) {
        if (!folded.contains(word)) {
            return false;
        }
    }
    return true;
}

QString formatSize(qint64 bytes)
{
    Q_ASSERT(bytes >= 0);
    if (bytes < 1024) {
        return QStringLiteral("%1 B").arg(bytes);
    }
    static const char *units[] = {"KB", "MB", "GB", "TB"};
    double value = double(bytes);
    for (int i = 0; i < 4; ++i) {
        value /= 1024.0;
        if (value < 1024.0 || i == 3) {
            // Separador decimal do idioma (QLocale padrão): "1,4 KB" em português, "1.4 KB" em inglês.
            QLocale locale;
            locale.setNumberOptions(QLocale::OmitGroupSeparator);
            QString number = locale.toString(value, 'f', 1);
            const QString zero = locale.decimalPoint() + locale.zeroDigit();
            if (number.endsWith(zero)) {
                number.chop(zero.size());
            }
            return number + QLatin1Char(' ') + QLatin1String(units[i]);
        }
    }
    Q_UNREACHABLE();
}

QString countLabel(qint64 count, const QString &one, const QString &many)
{
    // Separador de milhar do idioma (QLocale padrão), como em formatSize: "20.200 itens".
    return (count == 1 ? one : many).arg(QLocale().toString(count));
}

QString formatDate(const QDateTime &moment, const QDateTime &now)
{
    const qint64 days = moment.date().daysTo(now.date());
    // Formato curto do idioma (QLocale padrão): "09:05" e "02/03/2026 09:05" em português.
    const QLocale locale;
    const QString time = locale.toString(moment.time(), QLocale::ShortFormat);
    if (days == 0) {
        return T("Hoje, %1").arg(time);
    }
    if (days == 1) {
        return T("Ontem, %1").arg(time);
    }
    return locale.toString(moment, QLocale::ShortFormat);
}

QString uniqueName(const QString &base, bool isFile, const std::function<bool(const QString &)> &exists)
{
    QString suffix = isFile ? QFileInfo(base).completeSuffix() : QString();
    if (suffix.size() + 1 >= base.size()) { // ".bashrc": sem radical, o número vai no fim
        suffix.clear();
    }
    const QString stem = suffix.isEmpty() ? base : base.chopped(suffix.size() + 1);
    QString candidate = base;
    for (int number = 2; exists(candidate); ++number) {
        candidate = suffix.isEmpty() ? QStringLiteral("%1 %2").arg(stem).arg(number) : QStringLiteral("%1 %2.%3").arg(stem).arg(number).arg(suffix);
    }
    return candidate;
}

QString nameProblem(const QString &name)
{
    if (name.isEmpty() || name != name.trimmed()) {
        return T("O nome não pode ser vazio nem começar ou terminar com espaço.");
    }
    if (name.contains(QLatin1Char('/')) || name.contains(QChar(0))) {
        return T("O nome não pode conter barra (/).");
    }
    if (name == QLatin1String(".") || name == QLatin1String("..")) {
        return T("Nome reservado: %1").arg(name);
    }
    if (name.toUtf8().size() > 255) {
        return T("O nome passa de 255 bytes.");
    }
    return {};
}

} // namespace Vitral

QString Vitral::renameStem(const QString &stem, int position, const QString &mode, const QString &first, const QString &second, int start)
{
    if (mode == QLatin1String("number")) {
        const QString number = QString::number(start + position);
        const qsizetype from = first.indexOf(QLatin1Char('#'));
        if (from < 0) {
            return first + number;
        }
        qsizetype to = from;
        while (to < first.size() && first.at(to) == QLatin1Char('#')) {
            ++to;
        }
        return first.left(from) + number.rightJustified(to - from, QLatin1Char('0')) + first.mid(to);
    }
    if (mode == QLatin1String("replace")) {
        return first.isEmpty() ? stem : QString(stem).replace(first, second);
    }
    if (mode == QLatin1String("lower")) {
        return stem.toLower();
    }
    if (mode == QLatin1String("upper")) {
        return stem.toUpper();
    }
    if (mode == QLatin1String("title")) {
        QString result = stem.toLower();
        bool wordStart = true;
        for (QChar &c : result) {
            if (wordStart && c.isLetter()) {
                c = c.toUpper();
            }
            wordStart = !c.isLetterOrNumber();
        }
        return result;
    }
    return stem;
}
