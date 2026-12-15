#include "dircounter.h"

#include <QFile>
#include <QMetaObject>
#include <QPointer>

#include <dirent.h>

DirCounter::DirCounter(QObject *parent)
    : QObject(parent)
{
    // Disco é o gargalo, não a CPU: poucas threads evitam disputar o mesmo disco.
    m_pool.setMaxThreadCount(2);
}

DirCounter::~DirCounter()
{
    m_pool.clear();
    m_pool.waitForDone();
}

int DirCounter::countNow(const QString &path, bool showHidden)
{
    // readdir direto: sem stat por item, o mais rápido para só contar.
    DIR *dir = opendir(QFile::encodeName(path).constData());
    if (!dir) {
        return -1;
    }
    int count = 0;
    while (const dirent *entry = readdir(dir)) {
        const char *name = entry->d_name;
        if (name[0] == '.' && (name[1] == '\0' || (name[1] == '.' && name[2] == '\0'))) {
            continue;
        }
        if (!showHidden && name[0] == '.') {
            continue;
        }
        ++count;
    }
    closedir(dir);
    return count;
}

int DirCounter::count(const QString &path, bool showHidden)
{
    const Key key{path, showHidden};
    const auto found = m_cache.constFind(key);
    if (found != m_cache.constEnd()) {
        return *found;
    }
    if (!m_pending.contains(key)) {
        m_pending.insert(key);
        QPointer<DirCounter> self(this);
        const quint64 generation = m_generation;
        m_pool.start([self, key, generation] {
            const int result = countNow(key.path, key.hidden);
            if (!self) {
                return;
            }
            QMetaObject::invokeMethod(self, [self, key, generation, result] {
                if (!self || generation != self->m_generation) {
                    return;
                }
                self->m_pending.remove(key);
                self->m_cache.insert(key, result);
                Q_EMIT self->counted(key.path);
            });
        });
    }
    return -1;
}

void DirCounter::invalidate(const QString &path)
{
    m_cache.remove(Key{path, false});
    m_cache.remove(Key{path, true});
}

void DirCounter::clear()
{
    ++m_generation;
    m_pool.clear();
    m_cache.clear();
    m_pending.clear();
}
