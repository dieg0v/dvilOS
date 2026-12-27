// SPDX-License-Identifier: GPL-2.0-or-later
#include "cursor.h"
#include "cursorsource.h"
#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "effect/effectwindow.h"
#include "input.h"
#include "pointer_input.h"

#include <QDBusConnection>
#include <QElapsedTimer>
#include <QIcon>
#include <QPointer>
#include <QTimer>
#include <memory>

namespace KWin
{

class DvilosHourglassEffect : public Effect
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.dvilos.LaunchFeedback")

public:
    DvilosHourglassEffect()
    {
        m_timeout.setSingleShot(true);
        m_finish.setSingleShot(true);
        connect(&m_timeout, &QTimer::timeout, this, [this] { stop(); });
        connect(&m_finish, &QTimer::timeout, this, [this] { stop(); });

        connect(effects, &EffectsHandler::startupAdded, this, [this](const QString &, const QIcon &) {
            start();
        });
        connect(effects, &EffectsHandler::startupRemoved, this, [this](const QString &) {
            finish();
        });
        connect(effects, &EffectsHandler::windowAdded, this, [this](EffectWindow *w) {
            if (isAppWindow(w)) {
                finish();
            }
        });
        connect(effects, &EffectsHandler::windowActivated, this, [this](EffectWindow *w) {
            // Launching an already running application may only activate its window.
            // Ignore the focus changes that happen immediately when a launcher closes.
            if (m_active && m_elapsed.elapsed() > 250 && isAppWindow(w)) {
                finish();
            }
        });
        connect(effects, &EffectsHandler::screenLockingChanged, this, [this](bool locked) {
            if (locked) {
                stop();
            }
        });
        connect(Cursors::self()->mouse(), &Cursor::cursorChanged, this, [this] {
            if (!m_active || m_changing) {
                return;
            }
            Cursor *cursor = Cursors::self()->mouse();
            if (cursor->source() != m_wait.get()) {
                m_previous = cursor->source();
                apply();
            }
        });

        QDBusConnection::sessionBus().registerObject(
            QStringLiteral("/DvilosLaunchFeedback"), this,
            QDBusConnection::ExportScriptableSlots);
    }

    ~DvilosHourglassEffect() override
    {
        QDBusConnection::sessionBus().unregisterObject(QStringLiteral("/DvilosLaunchFeedback"));
        stop();
    }

public Q_SLOTS:
    Q_SCRIPTABLE void start()
    {
        if (effects->isScreenLocked()) {
            return;
        }
        Cursor *cursor = Cursors::self()->mouse();
        if (!m_active) {
            m_wait = std::make_unique<ShapeCursorSource>();
            m_wait->setTheme(input()->pointer()->cursorTheme());
            m_wait->setShape(QByteArrayLiteral("wait"));
            if (m_wait->image().isNull()) {
                m_wait.reset();
                return;
            }
            m_previous = cursor->source();
            m_active = true;
        }
        m_elapsed.restart();
        m_finish.stop();
        m_timeout.start(5000);
        apply();
    }

    Q_SCRIPTABLE void stop()
    {
        m_timeout.stop();
        m_finish.stop();
        if (!m_active) {
            return;
        }
        m_active = false;
        Cursor *cursor = Cursors::self()->mouse();
        if (cursor->source() == m_wait.get()) {
            if (m_previous) {
                cursor->setSource(m_previous);
            } else {
                // Keep a valid cursor if the previous source disappeared.
                if (!m_fallback) {
                    m_fallback = std::make_unique<ShapeCursorSource>();
                    m_fallback->setTheme(input()->pointer()->cursorTheme());
                    m_fallback->setShape(QByteArrayLiteral("default"));
                }
                cursor->setSource(m_fallback.get());
            }
        }
        m_previous = nullptr;
        m_wait.reset();
    }

    Q_SCRIPTABLE QString status()
    {
        Cursor *cursor = Cursors::self()->mouse();
        auto *shape = qobject_cast<ShapeCursorSource *>(cursor->source());
        return QStringLiteral("active=%1;shape=%2;theme=%3;frame=%4")
            .arg(m_active ? QStringLiteral("true") : QStringLiteral("false"),
                 shape ? QString::fromUtf8(shape->shape()) : QStringLiteral("surface"),
                 cursor->themeName(),
                 shape ? QString::number(shape->image().cacheKey()) : QStringLiteral("0"));
    }

private:
    static bool isAppWindow(EffectWindow *w)
    {
        if (!w || w->isDeleted() || w->isDesktop() || w->isDock() || w->isPopupWindow()) {
            return false;
        }
        const QString cls = w->windowClass();
        if (cls.contains(QStringLiteral("plasmashell")) || cls.contains(QStringLiteral("crystal-dock"))
            || cls.contains(QStringLiteral("fuzzel"))) {
            return false;
        }
        return w->isNormalWindow() || w->isDialog();
    }

    void apply()
    {
        m_changing = true;
        Cursors::self()->mouse()->setSource(m_wait.get());
        m_changing = false;
    }

    void finish()
    {
        if (!m_active || m_finish.isActive()) {
            return;
        }
        // Keep fast launches visible long enough to be noticed.
        const int remaining = 700 - int(m_elapsed.elapsed());
        if (remaining > 0) {
            m_finish.start(remaining);
        } else {
            stop();
        }
    }

    std::unique_ptr<ShapeCursorSource> m_wait;
    std::unique_ptr<ShapeCursorSource> m_fallback;
    QPointer<CursorSource> m_previous;
    QTimer m_timeout;
    QTimer m_finish;
    QElapsedTimer m_elapsed;
    bool m_active = false;
    bool m_changing = false;
};

KWIN_EFFECT_FACTORY(DvilosHourglassEffect, "metadata.json")

}

#include "hourglass.moc"
