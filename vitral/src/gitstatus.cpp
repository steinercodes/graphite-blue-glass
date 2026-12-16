#include "gitstatus.h"

#include "i18n.h"

#include <QProcess>
#include <QStandardPaths>

namespace
{
constexpr int Delay = 400; // ms para agrupar mudanças seguidas na pasta

// Ordem de gravidade, para o estado de uma pasta a partir do que há dentro.
int weight(const QString &state)
{
    static const QHash<QString, int> order{
        {QStringLiteral("ignored"), 1},
        {QStringLiteral("untracked"), 2},
        {QStringLiteral("added"), 3},
        {QStringLiteral("staged"), 4},
        {QStringLiteral("modified"), 5},
        {QStringLiteral("conflict"), 6},
    };
    return order.value(state);
}

QString stateFor(QChar x, QChar y)
{
    if (x == QLatin1Char('?')) {
        return QStringLiteral("untracked");
    }
    if (x == QLatin1Char('!')) {
        return QStringLiteral("ignored");
    }
    const QString code = QString(x) + y;
    if (x == QLatin1Char('U') || y == QLatin1Char('U') || code == QLatin1String("AA") || code == QLatin1String("DD")) {
        return QStringLiteral("conflict");
    }
    if (y != QLatin1Char(' ')) {
        return QStringLiteral("modified"); // mudança ainda fora do índice
    }
    return x == QLatin1Char('A') ? QStringLiteral("added") : QStringLiteral("staged");
}
} // namespace

GitStatus::GitStatus(QObject *parent)
    : QObject(parent)
    , m_git(QStandardPaths::findExecutable(QStringLiteral("git")))
{
    m_delay.setSingleShot(true);
    connect(&m_delay, &QTimer::timeout, this, &GitStatus::start);
}

GitStatus::~GitStatus()
{
    // A leitura atual e as abandonadas que ainda não terminaram.
    for (QProcess *process : findChildren<QProcess *>()) {
        process->disconnect(this);
        process->kill();
        process->waitForFinished(1000);
    }
}

GitStatus::Result GitStatus::parse(const QByteArray &output, const QString &prefix)
{
    Result result;
    const QList<QByteArray> fields = output.split('\0');
    for (qsizetype i = 0; i < fields.size(); ++i) {
        const QString field = QString::fromUtf8(fields.at(i));
        if (field.startsWith(QLatin1String("## "))) {
            // "## main...origin/main [à frente 1]" ou "## No commits yet on main"
            QString branch = field.mid(3).section(QLatin1String("..."), 0, 0).section(QLatin1Char(' '), 0, 0);
            if (field.startsWith(QLatin1String("## No commits yet on "))) {
                branch = field.mid(21);
            } else if (field.startsWith(QLatin1String("## HEAD (no branch)"))) {
                branch = QStringLiteral("HEAD");
            }
            result.branch = branch;
            continue;
        }
        if (field.size() < 4) {
            continue;
        }
        const QChar x = field.at(0);
        const QChar y = field.at(1);
        const QString path = field.mid(3);
        if (x == QLatin1Char('R') || x == QLatin1Char('C')) {
            ++i; // o caminho de origem vem no campo seguinte
        }
        if (!path.startsWith(prefix)) {
            continue;
        }
        const QString rest = path.mid(prefix.size());
        const QString name = rest.section(QLatin1Char('/'), 0, 0);
        if (name.isEmpty()) {
            continue;
        }
        const QString state = stateFor(x, y);
        const QString current = result.states.value(name);
        if (weight(state) > weight(current)) {
            result.states.insert(name, state);
        }
    }
    return result;
}

void GitStatus::setFolder(const QString &path)
{
    if (path == m_folder) {
        return;
    }
    m_folder = path;
    ++m_generation;
    if (m_process) {
        // Abandona a leitura da pasta anterior; o processo some quando terminar.
        QProcess *old = m_process;
        m_process = nullptr;
        old->disconnect(this);
        connect(old, &QProcess::finished, old, &QObject::deleteLater);
        old->kill();
    }
    clear();
    if (!m_folder.isEmpty()) {
        m_delay.start(0); // na troca de pasta, já
    }
}

void GitStatus::refresh()
{
    if (!m_folder.isEmpty() && m_inRepository) {
        m_delay.start(Delay);
    }
}

void GitStatus::clear()
{
    const bool had = m_inRepository || !m_states.isEmpty();
    m_states.clear();
    m_branch.clear();
    m_inRepository = false;
    if (had) {
        Q_EMIT changed();
    }
}

void GitStatus::spawn(const QStringList &arguments, const std::function<void(QProcess *)> &done)
{
    auto *process = new QProcess(this);
    m_process = process;
    process->setProgram(m_git);
    process->setArguments(arguments);
    // Sem prompts de credenciais nem editores: só leitura.
    QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
    env.insert(QStringLiteral("GIT_TERMINAL_PROMPT"), QStringLiteral("0"));
    env.insert(QStringLiteral("GIT_OPTIONAL_LOCKS"), QStringLiteral("0")); // não grava o índice
    process->setProcessEnvironment(env);
    const quint64 generation = m_generation;
    connect(process, &QProcess::finished, this, [this, process, generation, done] {
        process->deleteLater();
        if (generation != m_generation) {
            return;
        }
        m_process = nullptr;
        done(process);
    });
    // Sem o git (removido depois de aberto, por exemplo), o finished não vem: sem isto, a
    // leitura ficaria "em andamento" para sempre.
    connect(process, &QProcess::errorOccurred, this, [this, process, generation](QProcess::ProcessError error) {
        if (error != QProcess::FailedToStart) {
            return;
        }
        process->deleteLater();
        if (generation == m_generation) {
            m_process = nullptr;
            clear();
        }
    });
    process->start();
}

void GitStatus::start()
{
    if (m_folder.isEmpty() || m_git.isEmpty() || m_process) {
        if (m_process) {
            m_delay.start(Delay); // uma leitura em andamento: tenta de novo depois
        }
        return;
    }
    spawn({QStringLiteral("-C"), m_folder, QStringLiteral("rev-parse"), QStringLiteral("--show-prefix")}, [this](QProcess *process) {
        if (process->exitStatus() != QProcess::NormalExit || process->exitCode() != 0) {
            clear(); // fora de um repositório
            return;
        }
        checkConfig(QString::fromUtf8(process->readAllStandardOutput()).trimmed());
    });
}

void GitStatus::checkConfig(const QString &prefix)
{
    // O `git status` executa comandos que a configuração do próprio repositório manda:
    // core.fsmonitor e filtros (filter.*.clean/process). Um .git vindo de fora (um zip
    // baixado, por exemplo) rodaria código só por a pasta ser aberta. O fsmonitor é desligado
    // na linha de comando; um repositório que declara filtros ou fsmonitor na configuração
    // local fica sem o estado do Git. O `git config` só lê; os da configuração global são do
    // próprio usuário.
    spawn({QStringLiteral("-C"), m_folder, QStringLiteral("config"), QStringLiteral("--local"), QStringLiteral("--includes"),
           QStringLiteral("--name-only"), QStringLiteral("--get-regexp"), QStringLiteral("^(core\\.fsmonitor|filter\\..*)$")},
          [this, prefix](QProcess *process) {
              if (process->exitStatus() != QProcess::NormalExit) {
                  clear();
                  return;
              }
              if (process->exitCode() == 0) {
                  qInfo("%s", qPrintable(T("Vitral: %1 declara filtros ou fsmonitor na configuração local; estado do Git desligado nesta pasta").arg(m_folder)));
                  clear();
                  return;
              }
              if (process->exitCode() != 1) { // 1: nenhuma chave encontrada
                  clear();
                  return;
              }
              finishStatus(prefix);
          });
}

void GitStatus::finishStatus(const QString &prefix)
{
    spawn({QStringLiteral("-c"), QStringLiteral("core.fsmonitor=false"), QStringLiteral("-C"), m_folder, QStringLiteral("status"),
           QStringLiteral("--porcelain=v1"), QStringLiteral("-z"), QStringLiteral("--branch"), QStringLiteral("--ignored=matching"),
           QStringLiteral("--untracked-files=normal"), QStringLiteral("--"), QStringLiteral(".")},
          [this, prefix](QProcess *process) {
              if (process->exitStatus() != QProcess::NormalExit || process->exitCode() != 0) {
                  qWarning("%s", qPrintable(T("Vitral: git status falhou em %1: %2").arg(m_folder, QString::fromLocal8Bit(process->readAllStandardError()))));
                  clear();
                  return;
              }
              const Result result = parse(process->readAllStandardOutput(), prefix);
              m_states = result.states;
              m_branch = result.branch;
              m_inRepository = true;
              Q_EMIT changed();
          });
}
