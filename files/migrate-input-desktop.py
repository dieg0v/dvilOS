#!/usr/bin/env python3
"""One-time dvilOS input, shortcut and dock defaults.

Each pointer device is initialized once. Later changes made by the user in
System Settings are preserved, including across logins and updates.
"""

import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "dvilos"
MARKER = STATE / "migrated-input-desktop-v1"
DEVICES = STATE / "pointer-defaults-v1.json"
SPEED_MARKER = STATE / "migrated-pointer-speed-v2"
TABBOX_MARKER = STATE / "migrated-tabbox-all-desktops-v1"
MACOS_SHORTCUTS_MARKER = STATE / "migrated-macos-shortcuts-v1"
SYSTEMSETTINGS_META_I_MARKER = STATE / "migrated-systemsettings-meta-i-v1"
POINTER_SPEED = "0.6"
TOUCHPADS = STATE / "touchpad-defaults-v1.json"
TOUCHPAD_SPEED = "0.3"
TOUCHPAD_SCROLL = "0.5"

BUSCTL = os.environ.get("DVILOS_BUSCTL") or shutil.which("busctl") or "busctl"
KWRITE = os.environ.get("DVILOS_KWRITE") or shutil.which("kwriteconfig6") or "kwriteconfig6"
KREAD = os.environ.get("DVILOS_KREAD") or shutil.which("kreadconfig6") or "kreadconfig6"
DBUS_MONITOR = os.environ.get("DVILOS_DBUS_MONITOR") or shutil.which("dbus-monitor") or "dbus-monitor"

runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
os.environ.setdefault("XDG_RUNTIME_DIR", runtime)
if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime}/bus"

META_D = 0x10000000 | ord("D")
CTRL_UP = 0x04000000 | 0x01000013
META_W = 0x10000000 | ord("W")
ALT_SPACE = 0x08000000 | 0x20
# KWin maps XF86LaunchA/XF86LaunchB (Apple F3/F4) to Qt::Key_LaunchA/B.
LAUNCH_A = 0x010000AC
LAUNCH_B = 0x010000AD
LAUNCH_0 = 0x010000A2
LAUNCH_1 = 0x010000A3


def run(args, check=True):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        if check:
            raise
        return None
    if result.returncode != 0:
        if check:
            raise RuntimeError(f"{' '.join(args[:4])}: {result.stderr.strip()}")
        return None
    return result.stdout


def dbus(dest, path, interface, method, signature="", *args, check=True):
    cmd = [BUSCTL, "--user", "--json=short", "call", dest, path, interface, method]
    if signature:
        cmd += [signature, *[str(a) for a in args]]
    out = run(cmd, check=check)
    if out is None:
        return None
    out = out.strip()
    if not out:
        return []
    return json.loads(out).get("data", [])


def has_owner(name):
    data = dbus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                "NameHasOwner", "s", name, check=False)
    return bool(data and data[0])


def write(file, groups, key, value):
    args = [KWRITE, "--file", str(CONFIG / file)]
    for group in groups:
        args += ["--group", str(group)]
    args += ["--key", key]
    if isinstance(value, bool):
        args += ["--type", "bool", "true" if value else "false"]
    else:
        args += [str(value)]
    run(args)


def read(file, groups, key, default=""):
    args = [KREAD, "--file", str(CONFIG / file)]
    for group in groups:
        args += ["--group", str(group)]
    args += ["--key", key, "--default", default]
    out = run(args)
    return out[:-1] if out.endswith("\n") else out


def unescape_group(s):
    def repl(m):
        token = m.group(1)
        if token.startswith("x"):
            return chr(int(token[1:], 16))
        return {"s": " ", "t": "\t", "n": "\n", "r": "\r", "\\": "\\"}.get(token, token)
    return re.sub(r"\\(x[0-9a-fA-F]{2}|.)", repl, s)


def saved_device_groups():
    path = CONFIG / "kcminputrc"
    groups = []
    if not path.is_file():
        return groups
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.fullmatch(r"\[Libinput\]\[(\d+)\]\[(\d+)\]\[(.*)\]", line.strip())
        if m:
            groups.append(["Libinput", m.group(1), m.group(2), unescape_group(m.group(3))])
    return groups


@contextlib.contextmanager
def locked():
    STATE.mkdir(parents=True, exist_ok=True)
    CONFIG.mkdir(parents=True, exist_ok=True)
    with open(STATE / "input-desktop.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def device_id(groups):
    return json.dumps(groups[1:], ensure_ascii=False)


def load_devices():
    if DEVICES.is_file():
        return set(json.loads(DEVICES.read_text(encoding="utf-8")))
    return set()


def save_devices(devices):
    tmp = DEVICES.with_suffix(".tmp")
    tmp.write_text(json.dumps(sorted(devices), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, DEVICES)


def shortcut(component, action):
    data = dbus("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel",
                "shortcut", "as", 4, component, action, "", "")
    return list(data[0]) if data else []


def set_shortcut(component, action, keys):
    # SetPresent (2) | NoAutoloading (4): store exactly these keys.
    dbus("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel",
         "setShortcut", "asaiu", 4, component, action, "", "", len(keys), *keys, 6)


def merge(existing, additions):
    result = [k for k in existing if k]
    for key in additions:
        if key not in result:
            result.append(key)
    return result


def migrate_shortcuts():
    live = has_owner("org.kde.kglobalaccel")
    if live:
        desktop = shortcut("kwin", "Show Desktop")
        set_shortcut("kwin", "Show Desktop", [k for k in desktop if k and k != META_D])
        set_shortcut("kwin", "Overview",
                     merge(shortcut("kwin", "Overview") or [CTRL_UP, META_W], [LAUNCH_A, LAUNCH_0]))
        set_shortcut("plasma-manager-commands.desktop", "launch-fuzzel",
                     merge(shortcut("plasma-manager-commands.desktop", "launch-fuzzel") or [ALT_SPACE],
                           [LAUNCH_B, LAUNCH_1]))
        return

    file = "kglobalshortcutsrc"

    def update(groups, key, default, change):
        value = read(file, groups, key, default)
        parts = value.split(",")
        active = [k for k in parts[0].split("\t") if k and k != "none"]
        parts[0] = "\t".join(change(active)) or "none"
        write(file, groups, key, ",".join(parts))

    update(["kwin"], "Show Desktop", "Meta+D,Meta+D,Peek at Desktop",
           lambda keys: [k for k in keys if k != "Meta+D"])
    update(["kwin"], "Overview", "Ctrl+Up\tMeta+W,Meta+W,Toggle Overview",
           lambda keys: merge(keys, ["Launch (A)", "Launch (0)"]))
    update(["services", "plasma-manager-commands.desktop"], "launch-fuzzel", "Alt+Space",
           lambda keys: merge(keys, ["Launch (B)", "Launch (1)"]))


def migrate_once():
    if MARKER.exists():
        return
    devices = load_devices()
    for group in (["Mouse"], ["Touchpad"],
                  ["Libinput", "Defaults", "Pointer"],
                  ["Libinput", "Defaults", "Touchpad"]):
        write("kcminputrc", group, "PointerAcceleration", POINTER_SPEED)
        write("kcminputrc", group, "NaturalScroll", False)

    for group in saved_device_groups():
        write("kcminputrc", group, "PointerAcceleration", POINTER_SPEED)
        write("kcminputrc", group, "NaturalScroll", False)

    migrate_shortcuts()

    # KWin reads these edge settings from [Windows], not [ScreenEdges].
    write("kwinrc", ["Windows"], "ElectricBorderPushbackPixels", "0")
    write("kwinrc", ["Windows"], "ElectricBorderDelay", "0")
    write("kwinrc", ["Windows"], "ElectricBorderCooldown", "0")
    write("kwinrc", ["Plugins"], "screenedgeEnabled", False)

    if has_owner("org.kde.KWin"):
        dbus("org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure", check=False)
        dbus("org.kde.KWin", "/Effects", "org.kde.kwin.Effects", "unloadEffect", "s", "screenedge", check=False)

    save_devices(devices)
    MARKER.write_text("migrated\n", encoding="utf-8")


# Qt key codes used to free KWin/Plasma Meta shortcuts for macOS-style Cmd shortcuts.
META = 0x10000000
CTRL = 0x04000000
ALT = 0x08000000
SHIFT = 0x02000000
KEY_DOWN = 0x01000015
CTRL_DOWN = CTRL | KEY_DOWN


def _meta(ch):
    return META | ord(ch)


# (component, action, keys to remove)
MACOS_SHORTCUT_REMOVALS = [
    ("kwin", "Overview", [_meta("W")]),
    ("kwin", "Edit Tiles", [_meta("T")]),
    ("kwin", "Grid View", [_meta("G")]),
    ("kwin", "Window Quick Tile Top", [META | 0x01000013]),
    ("kwin", "Window Quick Tile Bottom", [META | KEY_DOWN]),
    ("kwin", "view_zoom_in", [_meta("+"), _meta("=")]),
    ("kwin", "view_zoom_out", [_meta("-")]),
    ("kwin", "view_actual_size", [_meta("0")]),
    ("org_kde_powerdevil", "powerProfile", [_meta("B")]),
    ("org.kde.spectacle.desktop", "RecordRegion", [_meta("R"), META | SHIFT | ord("R")]),
    ("org.kde.spectacle.desktop", "RecordScreen", [META | ALT | ord("R")]),
    ("org.kde.spectacle.desktop", "RecordWindow", [META | CTRL | ord("R")]),
] + [
    ("plasmashell", f"activate task manager entry {n}", [_meta(str(n))])
    for n in range(1, 10)
]



_QT_SPECIAL = {
    "Up": 0x01000013, "Down": 0x01000015, "Left": 0x01000012, "Right": 0x01000014,
    "PgUp": 0x01000016, "PgDown": 0x01000017, "Esc": 0x01000000,
    "Launch (A)": 0x010000AC, "Launch (B)": 0x010000AD,
    "Launch (0)": 0x010000A2, "Launch (1)": 0x010000A3,
}
_QT_MODS = {"Meta": META, "Ctrl": CTRL, "Alt": ALT, "Shift": SHIFT}


def _unescape(k):
    return k.replace("\\t", "\t")


def qt_key(name):
    parts = name.split("+")
    mods = 0
    while len(parts) > 1 and parts[0] in _QT_MODS:
        mods |= _QT_MODS[parts.pop(0)]
    key = "+".join(parts)
    if key in _QT_SPECIAL:
        return mods | _QT_SPECIAL[key]
    if len(key) == 1:
        return mods | ord(key.upper())
    return name


def key_name(code):
    if not isinstance(code, int):
        return str(code)
    names = []
    for label, bit in (("Meta", META), ("Ctrl", CTRL), ("Alt", ALT), ("Shift", SHIFT)):
        if code & bit:
            names.append(label)
    key = code & 0x01FFFFFF
    special = {v: k for k, v in _QT_SPECIAL.items()}
    names.append(special.get(key, chr(key) if 0x20 <= key < 0x7F else str(key)))
    return "+".join(names)


def _split_keys(value):
    active = value.split(",")[0]
    return [k for k in active.split("\t") if k and k != "none"]


def migrate_macos_shortcuts():
    """Once: free Meta shortcuts that shadow macOS Cmd shortcuts, add Ctrl+Down.

    plasma-manager (overrideConfig = false) does not rewrite shortcut keys that
    already exist, so existing installs are updated here.
    """
    if MACOS_SHORTCUTS_MARKER.exists():
        return
    live = has_owner("org.kde.kglobalaccel")
    file = "kglobalshortcutsrc"

    def current(component, action):
        if live:
            return shortcut(component, action)
        groups = component.split("/")
        # Offline, the file stores key names; compare them as Qt key codes.
        return [qt_key(_unescape(k)) for k in _split_keys(read(file, groups, action, ""))]

    def store(component, action, keys):
        if live:
            set_shortcut(component, action, keys)
        else:
            groups = component.split("/")
            old = read(file, groups, action, "")
            parts = old.split(",") if old else ["", "", ""]
            while len(parts) < 3:
                parts.append("")
            parts[0] = "\t".join(key_name(k) for k in keys) if keys else "none"
            write(file, groups, action, ",".join(parts))

    for component, action, remove in MACOS_SHORTCUT_REMOVALS:
        keys = [k for k in current(component, action) if k]
        kept = [k for k in keys if k not in remove]
        if kept != keys:
            store(component, action, kept)

    expose = [k for k in current("kwin", "ExposeClass") if k]
    if CTRL_DOWN not in expose:
        store("kwin", "ExposeClass", expose + [CTRL_DOWN])

    STATE.mkdir(parents=True, exist_ok=True)
    MACOS_SHORTCUTS_MARKER.write_text("migrated\n", encoding="utf-8")


def migrate_systemsettings_meta_i():
    """Once: drop Meta+I from System Settings so Dolphin Properties can use Cmd+I."""
    if SYSTEMSETTINGS_META_I_MARKER.exists():
        return
    live = has_owner("org.kde.kglobalaccel")
    component = "systemsettings.desktop"
    action = "_launch"
    meta_i = META | ord("I")
    if live:
        keys = [k for k in shortcut(component, action) if k]
        kept = [k for k in keys if k != meta_i]
        if kept != keys:
            set_shortcut(component, action, kept)
    else:
        groups = ["services", component]
        old = read("kglobalshortcutsrc", groups, action, "")
        if old:
            parts = old.split(",")
            active = [k for k in parts[0].split("	") if k and k != "none"]
            kept = [k for k in active if k != "Meta+I"]
            if kept != active:
                parts[0] = "	".join(kept) or "none"
                write("kglobalshortcutsrc", groups, action, ",".join(parts))
    STATE.mkdir(parents=True, exist_ok=True)
    SYSTEMSETTINGS_META_I_MARKER.write_text("migrated\n", encoding="utf-8")


def migrate_tabbox():
    # Alt+Tab / Cmd+Tab should include windows from all virtual desktops.
    if TABBOX_MARKER.exists():
        return
    if read("kwinrc", ["TabBox"], "DesktopMode", "") != "0":
        write("kwinrc", ["TabBox"], "DesktopMode", "0")
        if has_owner("org.kde.KWin"):
            dbus("org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure", check=False)
    TABBOX_MARKER.write_text("migrated\n", encoding="utf-8")


def updated_speed(current):
    """Replace the previous default or an unset speed, preserving custom speeds."""
    if current is None or str(current).strip() == "":
        return POINTER_SPEED
    try:
        value = float(str(current).replace(",", "."))
    except ValueError:
        return POINTER_SPEED
    if value in (0.0, 0.5):
        return POINTER_SPEED
    return str(current)


def is_pointer_device(p):
    if not (p.get("pointer") or p.get("touchpad")):
        return False
    if p.get("touchpad"):
        return True
    return not (p.get("touch") or p.get("tabletTool") or p.get("tabletPad"))


def live_pointer_devices():
    if not has_owner("org.kde.KWin"):
        return []
    data = dbus("org.kde.KWin", "/org/kde/KWin/InputDevice", "org.freedesktop.DBus.Properties",
                "Get", "ss", "org.kde.KWin.InputDeviceManager", "devicesSysNames", check=False)
    if not data:
        return []
    result = []
    for dev in data[0]["data"]:
        path = f"/org/kde/KWin/InputDevice/{dev}"
        props = dbus("org.kde.KWin", path, "org.freedesktop.DBus.Properties", "GetAll",
                     "s", "org.kde.KWin.InputDevice", check=False)
        if props:
            p = {k: v["data"] for k, v in props[0].items()}
            if is_pointer_device(p):
                result.append((path, p))
    return result


def migrate_pointer_speed():
    # KWin Wayland only reads pointer speed from each device's own
    # [Libinput][vendor][product][name] group; generic defaults are ignored.
    if SPEED_MARKER.exists():
        return
    live = live_pointer_devices()
    groups = [["Mouse"], ["Touchpad"],
              ["Libinput", "Defaults", "Pointer"],
              ["Libinput", "Defaults", "Touchpad"]]
    groups += saved_device_groups()
    for _, p in live:
        if p.get("supportsPointerAcceleration"):
            groups.append(["Libinput", str(p["vendor"]), str(p["product"]), p["name"]])

    speeds = {}
    for group in groups:
        ident = json.dumps(group, ensure_ascii=False)
        if ident in speeds:
            continue
        current = read("kcminputrc", group, "PointerAcceleration", "")
        speed = updated_speed(current)
        speeds[ident] = speed
        if current != speed:
            write("kcminputrc", group, "PointerAcceleration", speed)
        if read("kcminputrc", group, "NaturalScroll", "") == "":
            write("kcminputrc", group, "NaturalScroll", False)

    for path, p in live:
        if p.get("supportsPointerAcceleration"):
            group = ["Libinput", str(p["vendor"]), str(p["product"]), p["name"]]
            speed = speeds[json.dumps(group, ensure_ascii=False)]
            set_property(path, "pointerAcceleration", "d", speed)
            if speed == POINTER_SPEED:
                write("kcminputrc", group, "PointerAcceleration", speed)
    SPEED_MARKER.write_text("migrated\n", encoding="utf-8")


def set_property(path, name, kind, value):
    dbus("org.kde.KWin", path, "org.freedesktop.DBus.Properties", "Set", "ssv",
         "org.kde.KWin.InputDevice", name, kind, value)


def apply_devices():
    if not has_owner("org.kde.KWin"):
        return False
    data = dbus("org.kde.KWin", "/org/kde/KWin/InputDevice", "org.freedesktop.DBus.Properties",
                "Get", "ss", "org.kde.KWin.InputDeviceManager", "devicesSysNames", check=False)
    if not data:
        return False
    devices = load_devices()
    changed = False
    try:
        for dev in data[0]["data"]:
            path = f"/org/kde/KWin/InputDevice/{dev}"
            result = dbus("org.kde.KWin", path, "org.freedesktop.DBus.Properties", "GetAll",
                          "s", "org.kde.KWin.InputDevice", check=False)
            if not result:
                continue
            p = {k: v["data"] for k, v in result[0].items()}
            if not is_pointer_device(p):
                continue
            group = ["Libinput", str(p["vendor"]), str(p["product"]), p["name"]]
            ident = device_id(group)
            if ident in devices:
                continue
            if p.get("supportsPointerAcceleration"):
                set_property(path, "pointerAcceleration", "d", POINTER_SPEED)
                write("kcminputrc", group, "PointerAcceleration", POINTER_SPEED)
            if p.get("supportsNaturalScroll"):
                set_property(path, "naturalScroll", "b", "false")
                write("kcminputrc", group, "NaturalScroll", False)
            devices.add(ident)
            changed = True
    finally:
        if changed:
            save_devices(devices)
    return True


def is_unset_or(value, default):
    if value is None or str(value).strip() == "":
        return True
    try:
        return float(str(value).replace(",", ".")) == float(default)
    except ValueError:
        return True


def apply_touchpads():
    # Slower pointer and scrolling on touchpads, applied once per device.
    # Values the user customized are preserved.
    if not has_owner("org.kde.KWin"):
        return
    done = set(json.loads(TOUCHPADS.read_text(encoding="utf-8"))) if TOUCHPADS.is_file() else set()
    changed = False
    try:
        for path, p in live_pointer_devices():
            if not p.get("touchpad"):
                continue
            group = ["Libinput", str(p["vendor"]), str(p["product"]), p["name"]]
            ident = device_id(group)
            if ident in done:
                continue
            if p.get("supportsPointerAcceleration") and is_unset_or(
                    read("kcminputrc", group, "PointerAcceleration", ""), POINTER_SPEED):
                set_property(path, "pointerAcceleration", "d", TOUCHPAD_SPEED)
                write("kcminputrc", group, "PointerAcceleration", TOUCHPAD_SPEED)
            if "scrollFactor" in p and is_unset_or(read("kcminputrc", group, "ScrollFactor", ""), 1.0):
                set_property(path, "scrollFactor", "d", TOUCHPAD_SCROLL)
                write("kcminputrc", group, "ScrollFactor", TOUCHPAD_SCROLL)
            done.add(ident)
            changed = True
    finally:
        if changed:
            tmp = TOUCHPADS.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(done), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, TOUCHPADS)


def apply():
    with locked():
        migrate_once()
        migrate_pointer_speed()
        migrate_tabbox()
        migrate_macos_shortcuts()
        migrate_systemsettings_meta_i()
        applied = apply_devices()
        if applied:
            apply_touchpads()
        return applied


def watch():
    # Listen before the initial scan so a device connected in between is not missed.
    monitor = subprocess.Popen(
        [DBUS_MONITOR, "--session",
         "type='signal',interface='org.kde.KWin.InputDeviceManager',member='deviceAdded'"],
        stdout=subprocess.PIPE, text=True, bufsize=1,
    )
    try:
        apply()
        pending = False
        for line in monitor.stdout:
            if "member=deviceAdded" in line:
                pending = True
                continue
            if pending and line.strip().startswith("string "):
                pending = False
                apply()
                # KWin may finish registering a hot-plugged device shortly after
                # announcing it. Already initialized devices are left unchanged.
                time.sleep(0.5)
                apply()
    finally:
        monitor.terminate()
        monitor.wait()
    return 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--watch":
        return watch()
    if len(sys.argv) > 1 and sys.argv[1] == "--wait":
        for _ in range(20):
            if apply():
                return 0
            time.sleep(0.5)
        return 0
    apply()
    return 0


if __name__ == "__main__":
    sys.exit(main())
