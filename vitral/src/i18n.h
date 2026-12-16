// Tradução dos textos do Vitral conforme o idioma do sistema (ADR 0019). Os catálogos i18n/*.po do
// repositório vão embutidos no programa (i18n.qrc); o texto em português, no código, é a chave.
// Sem funções do KIO, para ser testado sozinho.
#pragma once

#include <QByteArray>
#include <QHash>
#include <QObject>
#include <QString>
#include <QStringList>

namespace Vitral
{

// O primeiro idioma suportado (pt, en, es, it, de) da lista do sistema (QLocale::uiLanguages:
// "pt-BR", "de", "pt_BR.UTF-8"...); nenhum suportado, inglês.
QString chooseLanguage(const QStringList &uiLanguages);

// Lê um catálogo .po (só msgid e msgstr, sem contexto nem plural). Texto inválido: devolve vazio e
// preenche `error`.
QHash<QString, QString> parsePo(const QByteArray &data, QString *error);

// Passa a traduzir para `language`, com o catálogo embutido (:/i18n/<idioma>.po). O português não
// tem catálogo. Devolve false (e os textos ficam em português) se o catálogo faltar ou for inválido.
bool loadLanguage(const QString &language, QString *error);

// O texto no idioma carregado; sem tradução, o próprio texto.
QString translate(const QString &text);

} // namespace Vitral

// Marca e traduz um texto (lido por `matiz i18n`): só um literal, com .arg() para os valores.
inline QString T(const char *text)
{
    return Vitral::translate(QString::fromUtf8(text));
}

// O objeto `i18n` da QML: i18n.t("texto %1").arg(valor).
class Translator : public QObject
{
    Q_OBJECT
public:
    using QObject::QObject;
    Q_INVOKABLE QString t(const QString &text) const
    {
        return Vitral::translate(text);
    }
};
