// SPDX-License-Identifier: GPL-2.0-or-later
// Return keyboard focus to the Plasma desktop when a KwikLook preview opened
// from the desktop is closed. KWin itself activates the last application window.

(function () {
    const AppId = "io.github.strandzen.KwikLook";
    const previews = [];
    let lastActive = workspace.activeWindow;

    function same(a, b) {
        if (!a || !b) {
            return !a && !b;
        }
        return String(a.internalId) === String(b.internalId);
    }

    function isKwikLook(window) {
        return !!window && window.desktopFileName === AppId;
    }

    function find(window) {
        for (let i = 0; i < previews.length; ++i) {
            if (previews[i].id === String(window.internalId)) {
                return i;
            }
        }
        return -1;
    }

    function watch(window) {
        if (!window || !window.normalWindow || !isKwikLook(window) || find(window) !== -1) {
            return;
        }
        let origin = workspace.activeWindow;
        if (!origin || same(origin, window) || isKwikLook(origin)) {
            origin = lastActive;
        }
        if (!origin || !origin.desktopWindow) {
            return;
        }
        const entry = {
            id: String(window.internalId),
            desktop: origin,
            restore: false
        };
        previews.push(entry);
        // KWin emits closed before it activates the next window. This distinguishes
        // closing the preview itself from the user switching to another window.
        window.closed.connect(function () {
            entry.restore = same(workspace.activeWindow, window);
        });
    }

    function restore(desktop) {
        if (!desktop || desktop.deleted) {
            return;
        }
        let exists = false;
        const windows = workspace.windowList();
        for (let i = 0; i < windows.length; ++i) {
            if (same(windows[i], desktop)) {
                exists = true;
                break;
            }
        }
        if (!exists) {
            return;
        }
        if (!desktop.onAllDesktops && desktop.desktops.indexOf(workspace.currentDesktop) === -1) {
            return;
        }
        const active = workspace.activeWindow;
        if (active && isKwikLook(active) && !active.deleted) {
            return;
        }
        if (!same(active, desktop)) {
            workspace.activeWindow = desktop;
        }
    }

    workspace.windowActivated.connect(function (window) {
        if (window && !isKwikLook(window)) {
            lastActive = window;
        }
    });

    workspace.windowAdded.connect(watch);
    workspace.windowRemoved.connect(function (window) {
        if (!window) {
            return;
        }
        const i = find(window);
        if (i !== -1) {
            const entry = previews.splice(i, 1)[0];
            if (entry.restore) {
                // On Wayland, KWin has already chosen the fallback window here.
                restore(entry.desktop);
            }
        }
        if (lastActive && same(lastActive, window)) {
            lastActive = null;
        }
    });

    const windows = workspace.windowList();
    for (let i = 0; i < windows.length; ++i) {
        watch(windows[i]);
    }
})();
