# Roadmap

## Pending checks

- Apply and test moving files without a menu on the same disk (already committed).
- Fix Cmd+I for item info in Dolphin (still not working).

## Drag and drop

- Copy files when dragging with Option held, showing the green + cursor (Dolphin and desktop).

## macOS shortcuts

- Cmd+, to open preferences.
- Cmd+Shift+Delete to empty the trash.
- Cmd+E to eject a disk.
- Cmd+K to connect to a server.
- Cmd + backtick (`) to switch windows of the same app (Spanish layout).
- Fn+E to open the emoji picker.
- Window capture with Cmd+Shift+4 followed by Space.
- Cmd+Q to quit the whole app.
- Cmd+H to hide the app.
- Cmd+G to find the next match in KDE apps.

- Audit all macOS shortcuts against live bindings.
- Show macOS shortcuts instead of Linux ones in Dolphin menus.

## Desktop and apps

- Enter to rename selected files and folders (Dolphin and desktop).
- Smaller calendar popup (make 396x450 persist; anything smaller requires a QML change).
- Default image viewer.
- Dark logo in "About this system".
- Check the Trash and dvilOS Store icons in the dock (they look wrong).
- Look into disabling Dolphin tabs and opening everything in a new window.
- Look into removing Dolphin's editable location bar in the toolbar.
- Try an alternative file manager, such as Pantheon Files.

## Fixes

- Fix auto-hiding Dolphin scrollbars (plugin must walk up the parent chain; route the Dolphin daemon through the wrapper).
- Fix Cmd+Shift+4 region capture.
- Stop rebuilds from resetting the number of virtual desktops.
- Crystal Dock doesn't recognize some app IDs (e.g. grok-bot).
- dvilos-update checks out the latest tag and can drop newer local commits.

## Ideas

- Custom dvilOS theme (frosted glass, blur, window controls).
- macOS-style top-left menu.
- Custom Spotlight.
- Custom Control Center.
- dvilOS Preferences app.
- Rust SDK for dvilOS apps.
