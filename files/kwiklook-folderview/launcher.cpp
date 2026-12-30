// SPDX-License-Identifier: GPL-2.0-or-later
#include <KIO/PreviewJob>
#include <KWaylandExtras>
#include <KWindowSystem>

#include <QAbstractItemModel>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusPendingCall>
#include <QDir>
#include <QFileInfo>
#include <QGuiApplication>
#include <QQmlExtensionPlugin>
#include <QSet>
#include <QStandardPaths>
#include <QUrl>
#include <QWindow>
#include <QtQml/qqml.h>

namespace {
QUrl resolveLocalFile(QUrl url)
{
    if (!url.isValid() || !url.authority().isEmpty() || url.hasQuery() || url.hasFragment()) {
        return {};
    }
    if (url.scheme() == QStringLiteral("desktop")) {
        const QString path = url.path(QUrl::FullyDecoded);
        if (!path.startsWith(QLatin1Char('/')) || path.startsWith(QStringLiteral("//"))
            || path.contains(QChar::Null) || path.split(QLatin1Char('/')).contains(QStringLiteral(".."))) {
            return {};
        }
        const QString desktop = QStandardPaths::writableLocation(QStandardPaths::DesktopLocation);
        if (desktop.isEmpty() || !QDir::isAbsolutePath(desktop)) {
            return {};
        }
        url = QUrl::fromLocalFile(QDir(desktop).filePath(path.mid(1)));
    }
    if (!url.isLocalFile()) {
        return {};
    }
    const QFileInfo fi(url.toLocalFile());
    if (!fi.isFile()) {
        return {};
    }
    return QUrl::fromLocalFile(fi.absoluteFilePath());
}

void callKwikLookOpen(const QStringList &urls, int index, const QString &sessionId, const QString &token)
{
    QDBusMessage msg = QDBusMessage::createMethodCall(
        QStringLiteral("io.github.strandzen.KwikLook"),
        QStringLiteral("/Viewer"),
        QStringLiteral("io.github.strandzen.KwikLook.Viewer"),
        QStringLiteral("Open"));
    msg.setArguments({urls, index, sessionId, token});
    QDBusConnection::sessionBus().asyncCall(msg, 10000);
}
} // namespace

class KwikLookLauncher : public QObject
{
    Q_OBJECT
public:
    using QObject::QObject;

    Q_INVOKABLE bool preview(QAbstractItemModel *model)
    {
        if (!model || model->rowCount() <= 0 || model->rowCount() > 20000) {
            return false;
        }
        const auto roles = model->roleNames();
        const int selectedRole = roles.key("selected", -1);
        const int urlRole = roles.key("url", -1);
        const int blankRole = roles.key("blank", -1);
        if (selectedRole < 0 || urlRole < 0 || blankRole < 0) {
            return false;
        }

        QList<QUrl> selectedFiles;
        QSet<QUrl> seenSelected;
        const int rows = model->rowCount();
        for (int row = 0; row < rows; ++row) {
            const QModelIndex idx = model->index(row, 0);
            if (!model->data(idx, selectedRole).toBool() || model->data(idx, blankRole).toBool()) {
                continue;
            }
            const QUrl file = resolveLocalFile(model->data(idx, urlRole).toUrl());
            // Fail closed on folders, virtual entries, or remote URLs.
            if (file.isEmpty()) {
                return false;
            }
            if (!seenSelected.contains(file)) {
                seenSelected.insert(file);
                selectedFiles.push_back(file);
            }
            if (selectedFiles.size() > 128) {
                return false;
            }
        }
        if (selectedFiles.isEmpty()) {
            return false;
        }

        QStringList urls;
        int startIndex = 0;
        if (selectedFiles.size() == 1) {
            const QUrl target = selectedFiles.first();
            QSet<QUrl> seenAll;
            for (int row = 0; row < rows; ++row) {
                const QModelIndex idx = model->index(row, 0);
                if (model->data(idx, blankRole).toBool()) {
                    continue;
                }
                const QUrl file = resolveLocalFile(model->data(idx, urlRole).toUrl());
                if (file.isEmpty() || seenAll.contains(file)) {
                    continue;
                }
                seenAll.insert(file);
                if (file == target) {
                    startIndex = urls.size();
                }
                urls.push_back(file.toString());
            }
            if (urls.isEmpty()) {
                urls.push_back(target.toString());
                startIndex = 0;
            }
        } else {
            urls.reserve(selectedFiles.size());
            for (const QUrl &u : selectedFiles) {
                urls.push_back(u.toString());
            }
        }

        const QString sessionId = QStringLiteral("desktop/%1/%2")
                                      .arg(QDBusConnection::sessionBus().baseService())
                                      .arg(++m_counter);

        QWindow *win = QGuiApplication::focusWindow();
        if (KWindowSystem::isPlatformWayland() && win) {
            KWaylandExtras::xdgActivationToken(win, QStringLiteral("io.github.strandzen.KwikLook"))
                .then(this, [urls, startIndex, sessionId](const QString &token) {
                    callKwikLookOpen(urls, startIndex, sessionId, token);
                });
        } else {
            callKwikLookOpen(urls, startIndex, sessionId, QString());
        }
        return true;
    }

private:
    quint64 m_counter = 0;
};

class DvilosThumbnailPlugins : public QObject
{
    Q_OBJECT
public:
    using QObject::QObject;

    Q_INVOKABLE QStringList withoutFolders(const QStringList &configured) const
    {
        QStringList plugins = configured.isEmpty()
            ? KIO::PreviewJob::defaultPlugins()
            : configured;
        plugins.removeAll(QStringLiteral("directorythumbnail"));
        // An empty list would make Folder View use all default plugins.
        if (plugins.isEmpty()) {
            plugins.append(QStringLiteral("dvilos-no-preview-plugins"));
        }
        return plugins;
    }
};

class KwikLookFolderViewPlugin final : public QQmlExtensionPlugin
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    using QQmlExtensionPlugin::QQmlExtensionPlugin;
    void registerTypes(const char *uri) override
    {
        qmlRegisterType<KwikLookLauncher>(uri, 1, 0, "Launcher");
        qmlRegisterType<DvilosThumbnailPlugins>(uri, 1, 0, "ThumbnailPlugins");
    }
};

#include "launcher.moc"
