import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as Plasma5Support

PlasmoidItem {
    id: root

    property string currentVersion: "@DVILOS_VERSION@"
    property string latestVersion: "@DVILOS_VERSION@"
    property string latestTag: ""
    property bool updateAvailable: false
    property string statusKind: "up_to_date"
    property string releaseName: ""
    property string releaseNotes: ""
    property string releaseUrl: "https://github.com/dieg0v/dvilOS/releases"
    property string checkedAt: ""
    property bool checking: false
    property bool confirmingUpdate: false
    property int appUpdatesCount: 0

    readonly property string readCacheCmd: "cat \"$HOME/.cache/dvilos-update/status.json\" 2>/dev/null || true"
    readonly property string readAppUpdatesCmd: "cat \"$HOME/.cache/dvilos-store/updates-status.json\" 2>/dev/null || true"
    readonly property string openStoreUpdatesCmd: "nohup dvilos-store --updates >/dev/null 2>&1 &"
    readonly property string checkNowCmd: "dvilos-update --check"
    readonly property string openVortaCmd: "nohup vorta >/dev/null 2>&1 &"
    readonly property string runUpdateCmd: "nohup ghostty -e dvilos-update --interactive >/dev/null 2>&1 &"

    // Popup colors follow the active Plasma color scheme. The light values are
    // the original ones; the dark values are used when the scheme background is dark.
    readonly property bool darkTheme: {
        var c = Kirigami.Theme.backgroundColor;
        return (0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b) < 0.5;
    }
    readonly property color cardColor: darkTheme ? Qt.rgba(1, 1, 1, 0.06) : "#ffffff"
    readonly property color cardBorderColor: darkTheme ? Qt.rgba(1, 1, 1, 0.14) : "#d1d1d6"
    readonly property color notesColor: darkTheme ? Qt.rgba(1, 1, 1, 0.04) : "#f5f5f7"
    readonly property color badgeUpdateColor: darkTheme ? Qt.rgba(245 / 255, 158 / 255, 11 / 255, 0.18) : "#fff4e5"
    readonly property color badgeOkColor: darkTheme ? Qt.rgba(52 / 255, 199 / 255, 89 / 255, 0.18) : "#eaf7ee"
    readonly property color badgeUpdateTextColor: darkTheme ? "#fbbf24" : "#b45309"
    readonly property color badgeOkTextColor: darkTheme ? "#4ade80" : "#15803d"
    readonly property color warningTextColor: darkTheme ? "#fbbf24" : "#b45309"
    readonly property color accentTextColor: darkTheme ? "#4da3ff" : "#007aff"
    readonly property color idleButtonColor: darkTheme ? Qt.rgba(1, 1, 1, 0.10) : "#ededf0"
    readonly property color idleButtonHoverColor: darkTheme ? Qt.rgba(1, 1, 1, 0.16) : "#e5e5ea"
    readonly property color idleButtonDownColor: darkTheme ? Qt.rgba(1, 1, 1, 0.22) : "#d1d1d6"
    readonly property color idleButtonBorderColor: darkTheme ? Qt.rgba(1, 1, 1, 0.18) : "#c7c7cc"
    readonly property color idleButtonTextColor: darkTheme ? Kirigami.Theme.textColor : "#1d1d1f"
    readonly property color appUpdatesColor: darkTheme ? Qt.rgba(0, 122 / 255, 1, 0.16) : "#f0f7ff"
    readonly property color appUpdatesBorderColor: darkTheme ? Qt.rgba(77 / 255, 163 / 255, 1, 0.45) : "#bfdbfe"
    readonly property color appUpdatesTextColor: darkTheme ? "#93c5fd" : "#1e3a8a"
    readonly property color backupWarnColor: darkTheme ? Qt.rgba(245 / 255, 158 / 255, 11 / 255, 0.14) : "#fff8eb"
    readonly property color disabledButtonColor: darkTheme ? Qt.rgba(1, 1, 1, 0.05) : "#f2f2f4"
    readonly property color disabledButtonBorderColor: darkTheme ? Qt.rgba(1, 1, 1, 0.10) : "#dcdce0"
    readonly property color disabledButtonTextColor: darkTheme ? Qt.rgba(1, 1, 1, 0.35) : "#a1a1a6"
    readonly property color backupWarnTextColor: darkTheme ? "#fcd34d" : "#92400e"

    // Top bar status dot: orange when there are system or app updates, gray when
    // the last check failed (or nothing was checked yet), green otherwise.
    readonly property bool anyUpdates: root.updateAvailable || root.appUpdatesCount > 0
    readonly property bool statusUnknown: !root.anyUpdates
        && (root.statusKind === "error" || root.checkedAt.length === 0)
    readonly property color statusDotColor: root.anyUpdates ? "#ff9f0a" : (root.statusUnknown ? "#8e8e93" : "#34c759")

    preferredRepresentation: compactRepresentation
    toolTipMainText: "dvilOS " + root.currentVersion
    toolTipSubText: root.updateAvailable
        ? "Nueva versión disponible: dvilOS " + root.latestVersion
        : (root.appUpdatesCount > 0
            ? (root.appUpdatesCount === 1
                ? "1 actualización de app disponible"
                : root.appUpdatesCount + " actualizaciones de apps disponibles")
            : "Sistema actualizado")

    function applyStatusJson(raw) {
        if (!raw || raw.trim().length === 0) {
            return;
        }
        try {
            var data = JSON.parse(raw);
            if (data.current) root.currentVersion = String(data.current);
            if (data.latest !== undefined) root.latestVersion = String(data.latest);
            if (data.latest_tag !== undefined) root.latestTag = String(data.latest_tag);
            root.updateAvailable = Boolean(data.update_available);
            if (data.status) root.statusKind = String(data.status);
            if (data.release_name !== undefined) root.releaseName = String(data.release_name);
            if (data.release_notes !== undefined) root.releaseNotes = String(data.release_notes);
            if (data.release_url) root.releaseUrl = String(data.release_url);
            if (data.checked_at !== undefined) root.checkedAt = String(data.checked_at);
        } catch (e) {
            // Ignore partial or malformed cache files
        }
    }

    function applyAppUpdatesJson(raw) {
        if (!raw || raw.trim().length === 0) {
            root.appUpdatesCount = 0;
            return;
        }
        try {
            var data = JSON.parse(raw);
            root.appUpdatesCount = Math.max(0, parseInt(data.availableCount || 0, 10) || 0);
        } catch (e) {
            root.appUpdatesCount = 0;
        }
    }

    function readCachedStatus() {
        execSource.connectSource(root.readCacheCmd);
        execSource.connectSource(root.readAppUpdatesCmd);
    }

    function checkNow() {
        if (root.checking) return;
        root.checking = true;
        execSource.connectSource(root.checkNowCmd);
    }

    Plasma5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var stdout = data["stdout"] || "";
            if (sourceName === root.readCacheCmd) {
                root.applyStatusJson(stdout);
            } else if (sourceName === root.readAppUpdatesCmd) {
                root.applyAppUpdatesJson(stdout);
            } else if (sourceName === root.checkNowCmd) {
                root.checking = false;
                root.applyStatusJson(stdout);
            }
            execSource.disconnectSource(sourceName);
        }
    }

    Timer {
        id: pollCacheTimer
        interval: 5000
        running: true
        repeat: true
        onTriggered: root.readCachedStatus()
    }

    Component.onCompleted: {
        root.readCachedStatus();
    }

    onExpandedChanged: {
        if (!root.expanded) {
            root.confirmingUpdate = false;
        } else {
            root.readCachedStatus();
        }
    }

    compactRepresentation: Item {
        id: compactRoot
        // Icon only: fixed square so the panel does not reserve room for text.
        Layout.minimumWidth: Math.max(compactRoot.height, 28)
        Layout.preferredWidth: Math.max(compactRoot.height, 28)
        Layout.maximumWidth: Math.max(compactRoot.height, 28)
        Layout.fillHeight: true

        Rectangle {
            anchors.fill: parent
            anchors.topMargin: 2
            anchors.bottomMargin: 2
            radius: 6
            color: compactMouse.containsMouse || root.expanded
                ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.10)
                : "transparent"
        }

        Item {
            anchors.centerIn: parent
            width: 18
            height: 18

            Kirigami.Icon {
                anchors.fill: parent
                source: Qt.resolvedUrl("system-update-symbolic.svg")
                isMask: true
                color: Kirigami.Theme.textColor
                opacity: root.checking ? 0.6 : 1
            }

            Rectangle {
                width: 8
                height: 8
                radius: 4
                color: root.statusDotColor
                border.color: Kirigami.Theme.backgroundColor
                border.width: 1
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.topMargin: -2
                anchors.rightMargin: -2
            }
        }

        MouseArea {
            id: compactMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expanded = !root.expanded
        }
    }

    fullRepresentation: Item {
        // Always fit the content, even if Plasma saved a larger popup size:
        // minimum = preferred = maximum, and Plasma clamps saved sizes to these.
        Layout.minimumWidth: 340
        Layout.preferredWidth: 340
        Layout.maximumWidth: 340
        Layout.minimumHeight: mainColumn.implicitHeight + 28
        Layout.preferredHeight: mainColumn.implicitHeight + 28
        Layout.maximumHeight: mainColumn.implicitHeight + 28

        ColumnLayout {
            id: mainColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 14
            spacing: 12

            ColumnLayout {
                visible: !root.confirmingUpdate
                Layout.fillWidth: true
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Kirigami.Icon {
                        // Inverted logo when the popup background is dark.
                        source: root.darkTheme ? "dvilos-dark" : "dvilos"
                        Layout.preferredWidth: 22
                        Layout.preferredHeight: 22
                    }

                    PlasmaComponents3.Label {
                        text: "Actualizaciones de dvilOS"
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }

                    Rectangle {
                        radius: 9
                        color: root.updateAvailable ? root.badgeUpdateColor : root.badgeOkColor
                        border.color: root.updateAvailable ? "#f59e0b" : "#34c759"
                        border.width: 1
                        implicitWidth: badgeLabel.implicitWidth + 14
                        implicitHeight: badgeLabel.implicitHeight + 6

                        PlasmaComponents3.Label {
                            id: badgeLabel
                            anchors.centerIn: parent
                            text: root.updateAvailable ? "Nueva versión" : "Al día"
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            color: root.updateAvailable ? root.badgeUpdateTextColor : root.badgeOkTextColor
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    radius: 10
                    color: root.cardColor
                    border.color: root.cardBorderColor
                    border.width: 1
                    implicitHeight: infoCol.implicitHeight + 20

                    ColumnLayout {
                        id: infoCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 4

                        PlasmaComponents3.Label {
                            text: "Versión instalada: dvilOS " + root.currentVersion
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }

                        PlasmaComponents3.Label {
                            visible: root.updateAvailable
                            text: "Nueva versión disponible: dvilOS " + root.latestVersion
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            color: root.accentTextColor
                        }

                        PlasmaComponents3.Label {
                            visible: !root.updateAvailable && root.statusKind === "no_releases"
                            text: "Aún no hay Releases publicadas en GitHub."
                            font.pixelSize: 12
                            opacity: 0.72
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        PlasmaComponents3.Label {
                            visible: !root.updateAvailable && root.statusKind === "error"
                            text: "No se pudo conectar con GitHub Releases."
                            font.pixelSize: 12
                            color: root.warningTextColor
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        PlasmaComponents3.Label {
                            visible: !root.updateAvailable && root.statusKind !== "no_releases" && root.statusKind !== "error"
                            text: "Sistema actualizado"
                            font.pixelSize: 12
                            opacity: 0.72
                        }

                        PlasmaComponents3.Label {
                            visible: root.checkedAt.length > 0
                            text: "Última comprobación: " + root.checkedAt
                            font.pixelSize: 11
                            opacity: 0.55
                        }
                    }
                }

                Rectangle {
                    visible: root.updateAvailable && root.releaseNotes.trim().length > 0
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(92, notesText.implicitHeight + 16)
                    radius: 8
                    color: root.notesColor
                    border.color: root.cardBorderColor
                    border.width: 1
                    clip: true

                    Flickable {
                        anchors.fill: parent
                        anchors.margins: 8
                        contentHeight: notesText.implicitHeight
                        clip: true

                        PlasmaComponents3.Label {
                            id: notesText
                            width: parent.width
                            text: root.releaseNotes.trim()
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                            opacity: 0.85
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    PlasmaComponents3.Button {
                        id: checkButton
                        text: root.checking ? "Comprobando..." : "Comprobar"
                        icon.name: "view-refresh"
                        enabled: !root.checking
                        Layout.fillWidth: true
                        onClicked: root.checkNow()
                    }

                    PlasmaComponents3.Button {
                        id: updateBtn
                        implicitHeight: checkButton.implicitHeight
                        Layout.minimumHeight: checkButton.implicitHeight
                        Layout.preferredHeight: checkButton.implicitHeight
                        Layout.maximumHeight: checkButton.implicitHeight
                        Layout.alignment: Qt.AlignVCenter
                        leftPadding: 12
                        rightPadding: 12
                        topPadding: 6
                        bottomPadding: 6
                        text: "Actualizar"
                        enabled: root.updateAvailable && !root.checking
                        Layout.fillWidth: true
                        onClicked: root.confirmingUpdate = true

                        background: Rectangle {
                            radius: 6
                            color: !updateBtn.enabled
                                ? root.disabledButtonColor
                                : (updateBtn.down ? "#0062cc" : (updateBtn.hovered ? "#1a88ff" : "#007aff"))
                            border.color: !updateBtn.enabled
                                ? root.disabledButtonBorderColor
                                : (updateBtn.down ? "#0062cc" : "#007aff")
                            border.width: 1
                        }

                        contentItem: PlasmaComponents3.Label {
                            text: updateBtn.text
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            color: !updateBtn.enabled ? root.disabledButtonTextColor : "#ffffff"
                        }
                    }
                }

                Rectangle {
                    visible: root.appUpdatesCount > 0
                    Layout.fillWidth: true
                    radius: 8
                    color: root.appUpdatesColor
                    border.color: root.appUpdatesBorderColor
                    border.width: 1
                    implicitHeight: appUpdRow.implicitHeight + 14

                    RowLayout {
                        id: appUpdRow
                        anchors.fill: parent
                        anchors.margins: 7
                        spacing: 8

                        PlasmaComponents3.Label {
                            text: root.appUpdatesCount === 1
                                ? "1 actualización de app disponible"
                                : root.appUpdatesCount + " actualizaciones de apps disponibles"
                            font.pixelSize: 12
                            color: root.appUpdatesTextColor
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        PlasmaComponents3.Button {
                            text: "Abrir tienda"
                            onClicked: {
                                execSource.connectSource(root.openStoreUpdatesCmd);
                                root.expanded = false;
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                visible: root.confirmingUpdate
                Layout.fillWidth: true
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Kirigami.Icon {
                        source: "dialog-warning"
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 24
                    }

                    PlasmaComponents3.Label {
                        text: root.updateAvailable
                            ? "¿Estás completamente seguro de que quieres actualizar dvilOS a la versión " + root.latestVersion + "?"
                            : "¿Estás completamente seguro de que quieres ejecutar la actualización de dvilOS?"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    radius: 8
                    color: root.backupWarnColor
                    border.color: "#f59e0b"
                    border.width: 1
                    implicitHeight: backupWarnLabel.implicitHeight + 16

                    PlasmaComponents3.Label {
                        id: backupWarnLabel
                        anchors.fill: parent
                        anchors.margins: 8
                        text: "Te recomendamos hacer una copia de seguridad antes de actualizar."
                        font.pixelSize: 12
                        color: root.backupWarnTextColor
                        wrapMode: Text.WordWrap
                    }
                }

                PlasmaComponents3.Button {
                    text: "Abrir Vorta (Backup)"
                    icon.name: "drive-harddisk"
                    Layout.fillWidth: true
                    onClicked: execSource.connectSource(root.openVortaCmd)
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    PlasmaComponents3.Button {
                        text: "Cancelar"
                        Layout.fillWidth: true
                        onClicked: root.confirmingUpdate = false
                    }

                    PlasmaComponents3.Button {
                        id: confirmBtn
                        implicitHeight: checkButton.implicitHeight
                        Layout.minimumHeight: checkButton.implicitHeight
                        Layout.preferredHeight: checkButton.implicitHeight
                        Layout.maximumHeight: checkButton.implicitHeight
                        Layout.alignment: Qt.AlignVCenter
                        leftPadding: 12
                        rightPadding: 12
                        topPadding: 6
                        bottomPadding: 6
                        text: "Sí, actualizar"
                        Layout.fillWidth: true
                        onClicked: {
                            root.confirmingUpdate = false;
                            root.expanded = false;
                            execSource.connectSource(root.runUpdateCmd);
                        }

                        background: Rectangle {
                            radius: 6
                            color: confirmBtn.down ? "#0062cc" : (confirmBtn.hovered ? "#1a88ff" : "#007aff")
                            border.color: "#007aff"
                            border.width: 1
                        }

                        contentItem: PlasmaComponents3.Label {
                            text: confirmBtn.text
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            color: "#ffffff"
                        }
                    }
                }
            }
        }
    }
}
