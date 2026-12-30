// SPDX-License-Identifier: GPL-2.0-or-later
#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "effect/quickeffect.h"

#include <QDBusConnection>
#include <QFileInfo>
#include <QPointer>
#include <QQmlComponent>
#include <QTimer>
#include <QUrl>

namespace KWin
{

class DvilosOverviewClickEffect : public Effect
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.dvilos.OverviewClick")

public:
    DvilosOverviewClickEffect()
    {
        m_retryTimer.setInterval(500);
        connect(&m_retryTimer, &QTimer::timeout, this, [this] {
            tryApply();
            if (isApplied() || m_loadFailed || ++m_retryCount >= 10) {
                m_retryTimer.stop();
            }
        });

        connect(effects, &EffectsHandler::activeFullScreenEffectChanged, this, [this] {
            if (!isApplied() && !m_loadFailed) {
                tryApply();
            }
        });

        QDBusConnection::sessionBus().registerObject(
            QStringLiteral("/DvilosOverviewClick"), this,
            QDBusConnection::ExportScriptableSlots);

        QTimer::singleShot(0, this, [this] {
            tryApply();
            if (!isApplied() && !m_loadFailed) {
                m_retryTimer.start();
            }
        });
    }

    ~DvilosOverviewClickEffect() override
    {
        m_retryTimer.stop();
        QDBusConnection::sessionBus().unregisterObject(QStringLiteral("/DvilosOverviewClick"));
        restore();
    }

    void reconfigure(ReconfigureFlags) override
    {
        if (!isApplied() && !m_loadFailed) {
            tryApply();
        }
    }

public Q_SLOTS:
    Q_SCRIPTABLE QString status() const
    {
        const bool hasOverview = !m_overview.isNull();
        const bool applied = isApplied();
        QString delegateStatus = QStringLiteral("None");
        if (m_customDelegate) {
            switch (m_customDelegate->status()) {
            case QQmlComponent::Null:
                delegateStatus = QStringLiteral("Null");
                break;
            case QQmlComponent::Ready:
                delegateStatus = QStringLiteral("Ready");
                break;
            case QQmlComponent::Loading:
                delegateStatus = QStringLiteral("Loading");
                break;
            case QQmlComponent::Error:
                delegateStatus = QStringLiteral("Error");
                break;
            }
        }
        return QStringLiteral("applied=%1;overview=%2;hasOriginal=%3;delegateStatus=%4;qml=%5;error=%6")
            .arg(applied ? QStringLiteral("true") : QStringLiteral("false"),
                 hasOverview ? QStringLiteral("true") : QStringLiteral("false"),
                 m_originalDelegate ? QStringLiteral("true") : QStringLiteral("false"),
                 delegateStatus,
                 QStringLiteral(DVILOS_OVERVIEW_QML_MAIN),
                 m_lastError);
    }

private:
    bool isApplied() const
    {
        return !m_overview.isNull() && m_customDelegate && m_overview->delegate() == m_customDelegate.data();
    }

    void ensureCustomDelegate()
    {
        if (m_customDelegate || m_loadFailed) {
            return;
        }

        const QString qmlPath = QStringLiteral(DVILOS_OVERVIEW_QML_MAIN);
        if (!QFileInfo::exists(qmlPath)) {
            m_loadFailed = true;
            m_lastError = QStringLiteral("QML file not found: ") + qmlPath;
            qWarning() << "dvilosoverviewclick:" << m_lastError;
            return;
        }

        QQmlEngine *engine = effects->qmlEngine();
        if (!engine) {
            m_lastError = QStringLiteral("KWin QML engine unavailable");
            qWarning() << "dvilosoverviewclick:" << m_lastError;
            return;
        }

        auto *component = new QQmlComponent(engine, this);
        m_customDelegate = component;
        connect(component, &QQmlComponent::statusChanged, this, [this](QQmlComponent::Status status) {
            if (status == QQmlComponent::Ready) {
                m_lastError.clear();
                tryApply();
            } else if (status == QQmlComponent::Error) {
                m_loadFailed = true;
                m_lastError = m_customDelegate ? m_customDelegate->errorString() : QStringLiteral("QML error");
                qWarning() << "dvilosoverviewclick: failed to load custom Overview QML, keeping original:" << m_lastError;
                restore();
            }
        });
        component->loadUrl(QUrl::fromLocalFile(qmlPath), QQmlComponent::PreferSynchronous);
        if (component->isError()) {
            m_loadFailed = true;
            m_lastError = component->errorString();
            qWarning() << "dvilosoverviewclick: failed to load custom Overview QML, keeping original:" << m_lastError;
        }
    }

    void tryApply()
    {
        auto *overview = qobject_cast<QuickSceneEffect *>(effects->findEffect(QStringLiteral("overview")));
        if (!overview) {
            m_overview.clear();
            m_originalDelegate.clear();
            return;
        }

        if (m_overview != overview) {
            m_overview = overview;
            m_originalDelegate.clear();
        }

        if (!m_originalDelegate && m_overview->delegate() && m_overview->delegate() != m_customDelegate.data()) {
            m_originalDelegate = m_overview->delegate();
        }

        ensureCustomDelegate();
        if (m_loadFailed || !m_customDelegate || m_customDelegate->status() != QQmlComponent::Ready) {
            return;
        }

        if (m_overview->delegate() != m_customDelegate.data()) {
            m_overview->setDelegate(m_customDelegate.data());
        }
    }

    void restore()
    {
        if (!m_overview) {
            return;
        }
        if (m_customDelegate && m_overview->delegate() == m_customDelegate.data()) {
            if (m_originalDelegate) {
                m_overview->setDelegate(m_originalDelegate.data());
            } else if (!m_overview->isRunning()) {
                m_overview->loadFromModule(QStringLiteral("org.kde.kwin.overview"), QStringLiteral("Main"));
            }
        }
    }

    QPointer<QuickSceneEffect> m_overview;
    QPointer<QQmlComponent> m_originalDelegate;
    QPointer<QQmlComponent> m_customDelegate;
    QTimer m_retryTimer;
    int m_retryCount = 0;
    bool m_loadFailed = false;
    QString m_lastError;
};

KWIN_EFFECT_FACTORY(DvilosOverviewClickEffect, "metadata.json")

} // namespace KWin

#include "overviewclick.moc"
