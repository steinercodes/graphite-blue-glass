// Conta os itens visíveis de pastas locais fora da thread da interface, com cache.
// O KDirModel conta na thread da interface (ChildCountRole); numa pasta com centenas de
// subpastas isso trava a rolagem. Aqui cada contagem vai para um QThreadPool próprio, e o
// resultado chega pelo sinal `counted`.
#pragma once

#include <QHash>
#include <QObject>
#include <QSet>
#include <QThreadPool>

class DirCounter : public QObject
{
    Q_OBJECT

public:
    explicit DirCounter(QObject *parent = nullptr);
    ~DirCounter() override;

    // Contagem já conhecida, ou -1 (e a contagem é pedida, se ainda não foi).
    int count(const QString &path, bool showHidden);

    // Esquece as contagens (a pasta mudou ou "mostrar ocultos" mudou).
    void invalidate(const QString &path);
    void clear();

    // Conta na hora, na thread atual. Usado pelas tarefas e pelos testes. -1 se ilegível.
    static int countNow(const QString &path, bool showHidden);

Q_SIGNALS:
    void counted(const QString &path);

private:
    struct Key {
        QString path;
        bool hidden;
        bool operator==(const Key &other) const { return path == other.path && hidden == other.hidden; }
    };
    friend size_t qHash(const Key &key, size_t seed) { return qHashMulti(seed, key.path, key.hidden); }

    QThreadPool m_pool;
    QHash<Key, int> m_cache;
    QSet<Key> m_pending;
    quint64 m_generation = 0; // descarta resultados pedidos antes de um clear()
};
