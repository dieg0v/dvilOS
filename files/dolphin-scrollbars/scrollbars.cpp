#include <QAbstractScrollArea>
#include <QApplication>
#include <QCoreApplication>
#include <QElapsedTimer>
#include <QEvent>
#include <QGraphicsOpacityEffect>
#include <QHash>
#include <QPointer>
#include <QScrollBar>
#include <QTimer>
#include <QVariantAnimation>
#include <QWidget>
#include <QWheelEvent>
#include <QtGui/qgenericplugin.h>

namespace {

QAbstractScrollArea *targetArea(QScrollBar *bar)
{
    auto *area = qobject_cast<QAbstractScrollArea *>(bar->parentWidget());
    if (!area)
        return nullptr;
    if (area->verticalScrollBar() != bar && area->horizontalScrollBar() != bar)
        return nullptr;
    if (area->inherits("KItemListContainer") || area->inherits("PlacesPanel"))
        return area;
    if (area->inherits("QScrollArea") && area->parentWidget()
        && area->parentWidget()->inherits("DolphinColumnsView"))
        return area;
    return nullptr;
}

class AutoHide : public QObject
{
public:
    explicit AutoHide(QScrollBar *bar)
        : QObject(bar), m_bar(bar), m_effect(new QGraphicsOpacityEffect(bar))
    {
        m_effect->setOpacity(0.0);
        bar->setGraphicsEffect(m_effect);
        m_timer.setSingleShot(true);
        m_timer.setInterval(900);
        m_fade.setDuration(180);
        m_fade.setStartValue(1.0);
        m_fade.setEndValue(0.0);
        m_created.start();

        connect(&m_timer, &QTimer::timeout, this, [this] {
            if (m_bar->isSliderDown()) {
                m_timer.start();
                return;
            }
            m_fade.stop();
            m_fade.setStartValue(m_effect->opacity());
            m_fade.start();
        });
        connect(&m_fade, &QVariantAnimation::valueChanged, this,
                [this](const QVariant &value) {
                    m_effect->setOpacity(value.toReal());
                });
        connect(bar, &QScrollBar::valueChanged, this, [this] {
            if (!m_bar->isVisible())
                return;
            if (m_created.elapsed() < 150 && !m_timer.isActive())
                return;
            reveal();
        });
        connect(bar, &QScrollBar::sliderPressed, this, [this] { reveal(); });
        connect(bar, &QScrollBar::sliderReleased, this, [this] { reveal(); });
    }

    void reveal()
    {
        if (!m_bar || m_bar->maximum() <= m_bar->minimum())
            return;
        m_fade.stop();
        m_effect->setOpacity(1.0);
        m_timer.start();
    }

    void reset()
    {
        m_timer.stop();
        m_fade.stop();
        if (m_effect)
            m_effect->setOpacity(0.0);
    }

private:
    QScrollBar *m_bar;
    QPointer<QGraphicsOpacityEffect> m_effect;
    QTimer m_timer;
    QVariantAnimation m_fade;
    QElapsedTimer m_created;
};

class Filter : public QObject
{
public:
    explicit Filter(QObject *parent = nullptr) : QObject(parent) {}

    void attachExisting()
    {
        if (!qobject_cast<QApplication *>(QCoreApplication::instance()))
            return;
        for (QWidget *w : QApplication::allWidgets()) {
            if (auto *bar = qobject_cast<QScrollBar *>(w))
                attach(bar);
        }
    }

protected:
    bool eventFilter(QObject *watched, QEvent *event) override
    {
        const QEvent::Type type = event->type();
        if (type != QEvent::Polish && type != QEvent::Show && type != QEvent::Hide
            && type != QEvent::Wheel && type != QEvent::ParentChange)
            return false;

        if (!watched->isWidgetType())
            return false;

        if (type == QEvent::Wheel) {
            // Preserve native wheel and touchpad handling. Show a scrollbar
            // even when the user scrolls while already at the end.
            auto *wheel = static_cast<QWheelEvent *>(event);
            const QPoint delta = wheel->pixelDelta().isNull()
                ? wheel->angleDelta() : wheel->pixelDelta();
            for (QWidget *w = static_cast<QWidget *>(watched); w; w = w->parentWidget()) {
                if (auto *area = qobject_cast<QAbstractScrollArea *>(w)) {
                    QScrollBar *bar = nullptr;
                    if (qAbs(delta.x()) > qAbs(delta.y()))
                        bar = area->horizontalScrollBar();
                    else if (!delta.isNull()) {
                        bar = area->verticalScrollBar();
                        if (!bar->isVisible() && area->horizontalScrollBar()->isVisible())
                            bar = area->horizontalScrollBar();
                    }
                    if (bar && bar->isVisible()) {
                        if (AutoHide *controller = attach(bar)) {
                            controller->reveal();
                            break;
                        }
                    }
                }
            }
            return false;
        }

        if (auto *bar = qobject_cast<QScrollBar *>(watched)) {
            AutoHide *controller = attach(bar);
            if (controller && type == QEvent::Hide)
                controller->reset();
        }
        return false;
    }

private:
    AutoHide *attach(QScrollBar *bar)
    {
        if (!bar)
            return nullptr;
        if (auto it = m_bars.constFind(bar); it != m_bars.constEnd())
            return it.value();
        if (!targetArea(bar))
            return nullptr;
        auto *controller = new AutoHide(bar);
        m_bars.insert(bar, controller);
        connect(bar, &QObject::destroyed, this, [this, bar] { m_bars.remove(bar); });
        return controller;
    }

    QHash<QScrollBar *, AutoHide *> m_bars;
};

class Plugin : public QGenericPlugin
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QGenericPluginFactoryInterface_iid FILE "scrollbars.json")

public:
    QObject *create(const QString &key, const QString &) override
    {
        if (key.compare(QStringLiteral("dvilos-dolphin-scrollbars"), Qt::CaseInsensitive) != 0)
            return nullptr;

        // Restore the inherited environment immediately. The loaded plugin
        // remains active only in this Dolphin process.
        QByteArray paths = qgetenv("QT_PLUGIN_PATH");
        const QByteArray own = qgetenv("DVILOS_SCROLLBAR_PLUGIN_PATH");
        if (!own.isEmpty()) {
            QList<QByteArray> list = paths.split(':');
            list.removeAll(own);
            if (list.isEmpty())
                qunsetenv("QT_PLUGIN_PATH");
            else
                qputenv("QT_PLUGIN_PATH", list.join(":"));
            qunsetenv("DVILOS_SCROLLBAR_PLUGIN_PATH");
        }

        auto *filter = new Filter;
        QCoreApplication::instance()->installEventFilter(filter);
        QTimer::singleShot(0, filter, [filter] { filter->attachExisting(); });
        return filter;
    }
};

}

#include "scrollbars.moc"
