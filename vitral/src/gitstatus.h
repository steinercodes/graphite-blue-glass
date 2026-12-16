// Estado no Git dos itens de uma pasta local, para os selos da visão e o ramo na barra de
// status. Roda `git rev-parse --show-prefix` e `git status --porcelain=v1 -z` em processos à
// parte, sem bloquear a interface; pastas fora de repositórios (e sistemas sem o git) não têm
// estado. Mudanças na pasta pedem uma nova leitura, agrupadas em 400 ms.
#pragma once

#include <QHash>
#include <QObject>
#include <QPointer>
#include <QTimer>

#include <functional>

class QProcess;

class GitStatus : public QObject
{
    Q_OBJECT

public:
    explicit GitStatus(QObject *parent = nullptr);
    ~GitStatus() override;

    // Pasta a acompanhar (caminho local); vazio desliga.
    void setFolder(const QString &path);
    // Pede uma nova leitura (agrupada).
    void refresh();

    // "modified", "staged", "added", "untracked", "conflict", "ignored" ou "" (sem mudança).
    QString stateOf(const QString &name) const { return m_states.value(name); }
    QString branch() const { return m_branch; }
    bool inRepository() const { return m_inRepository; }

    struct Result {
        QHash<QString, QString> states; // nome do filho direto da pasta -> estado
        QString branch;
    };
    // Lê a saída de `git status --porcelain=v1 -z --branch`. `prefix` é a pasta relativa à raiz
    // do repositório ("src/app/", ou vazio na raiz), como dá `git rev-parse --show-prefix`.
    // Pastas filhas recebem o estado mais grave do que há dentro delas.
    static Result parse(const QByteArray &output, const QString &prefix);

Q_SIGNALS:
    void changed();

private:
    void start();
    void checkConfig(const QString &prefix);
    void finishStatus(const QString &prefix);
    // Roda o git só para leitura; `done` recebe o processo terminado da pasta atual.
    void spawn(const QStringList &arguments, const std::function<void(QProcess *)> &done);
    void clear();

    QString m_folder;
    QString m_git;
    QTimer m_delay;
    QPointer<QProcess> m_process;
    QHash<QString, QString> m_states;
    QString m_branch;
    bool m_inRepository = false;
    quint64 m_generation = 0; // descarta respostas de uma pasta anterior
};
