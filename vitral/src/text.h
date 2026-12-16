// Funções puras do Vitral: tipo de arquivo, textos da interface e comparação de nomes.
// Sem dependência do KIO, para serem testadas sozinhas.
#pragma once

#include "i18n.h"

#include <QDateTime>
#include <functional>
#include <QString>

namespace Vitral
{

// Tipo de exibição de um item: escolhe o símbolo e a cor do tema (src/icons/places.toml).
struct Kind {
    QString id; // folder, text, image, audio, video, archive, code, script, file
    QString glyph;
    QString tint; // token de cor
    QString label; // no idioma carregado
};

// Pelo tipo MIME e pelo nome. `isDir` tem prioridade; scripts e código pela extensão.
Kind kindOf(const QString &name, const QString &mimeType, bool isDir);

// "Música" -> "musica": sem maiúsculas e sem acentos, para busca e ordenação.
QString fold(const QString &text);

// Todas as palavras de `query` aparecem em `name`, sem diferenciar maiúsculas e acentos.
bool matches(const QString &name, const QString &query);

// Tamanho em unidades de 1024, como o KDE, com o separador decimal do idioma: "512 B", "1,4 KB", "2 MB".
QString formatSize(qint64 bytes);

// "1 item", "2 itens"; com outra frase, os modelos traduzidos do singular e do plural, com %1 no
// lugar do número: countLabel(3, T("%1 pasta"), T("%1 pastas")).
QString countLabel(qint64 count, const QString &one = T("%1 item"), const QString &many = T("%1 itens"));

// "Hoje, 09:05", "Ontem, 18:00" ou "02/03/2026 09:05" (formato curto do idioma).
QString formatDate(const QDateTime &moment, const QDateTime &now = QDateTime::currentDateTime());

// Nome livre em `existing` a partir de `base`: "Nova pasta", "Nova pasta 2"... Em arquivos,
// o número vem antes da extensão ("Novo arquivo 2.txt").
QString uniqueName(const QString &base, bool isFile, const std::function<bool(const QString &)> &exists);

// Nome válido para um item dentro de uma pasta; vazio se válido, senão o motivo (traduzido).
QString nameProblem(const QString &name);

// Renomear em lote: o novo nome (sem extensão) do item na posição `position` da lista, a partir
// do nome atual sem extensão (`stem`). Modos:
// - "number": `first` é o modelo; a primeira sequência de '#' vira o número (com zeros à
//   esquerda: "Foto ###" -> "Foto 007"), começando em `start`; sem '#', o número vai no fim;
// - "replace": troca toda ocorrência de `first` por `second`;
// - "lower", "upper", "title": muda a caixa.
QString renameStem(const QString &stem, int position, const QString &mode, const QString &first, const QString &second, int start);

} // namespace Vitral
