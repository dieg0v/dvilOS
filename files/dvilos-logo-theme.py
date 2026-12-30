#!/usr/bin/env python3
"""Switch the top bar launcher (Kickoff) logo between the original dvilOS logo
and the inverted one, following the actual panel background.

The panel follows the Plasma style when that style ships its own colors
(the dvilOS style is always light); otherwise it follows the color scheme.
Only Kickoff widgets whose icon is "dvilos" or "dvilos-dark" are touched.
"""

import configparser
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

LIGHT_ICON = "dvilos"
DARK_ICON = "dvilos-dark"

KREAD = os.environ.get("DVILOS_KREAD") or shutil.which("kreadconfig6") or "kreadconfig6"
QDBUS = os.environ.get("DVILOS_QDBUS") or shutil.which("qdbus") or "qdbus"


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def data_dirs() -> list[Path]:
    home_data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    dirs = [home_data]
    for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
        if d:
            dirs.append(Path(d))
    return dirs


def read_ini(path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read(path, encoding="utf-8")
    except (OSError, configparser.Error):
        pass
    return parser


def window_background(path: Path) -> tuple[int, int, int] | None:
    parser = read_ini(path)
    if not parser.has_section("Colors:Window"):
        return None
    value = parser.get("Colors:Window", "BackgroundNormal", fallback="")
    try:
        r, g, b = (int(x) for x in value.split(",")[:3])
    except ValueError:
        return None
    return r, g, b


def find_scheme(name: str) -> Path | None:
    for d in data_dirs():
        candidate = d / "color-schemes" / f"{name}.colors"
        if candidate.is_file():
            return candidate
    return None


def panel_background() -> tuple[int, int, int] | None:
    cfg = config_home()
    style = read_ini(cfg / "plasmarc").get("Theme", "name", fallback="").strip() or "default"
    # A Plasma style with its own colors file overrides the color scheme.
    for d in [cfg] + data_dirs():
        colors = d / "plasma" / "desktoptheme" / style / "colors"
        if colors.is_file():
            bg = window_background(colors)
            if bg is not None:
                return bg
    kdeglobals = cfg / "kdeglobals"
    scheme = read_ini(kdeglobals).get("General", "ColorScheme", fallback="").strip()
    if scheme:
        path = find_scheme(scheme)
        if path is not None:
            bg = window_background(path)
            if bg is not None:
                return bg
    return window_background(kdeglobals)


def wanted_icon() -> str:
    bg = panel_background()
    if bg is None:
        return LIGHT_ICON
    r, g, b = bg
    luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    return DARK_ICON if luminance < 0.5 else LIGHT_ICON


def apply_live(icon: str) -> bool:
    script = """
var wanted = %s;
var known = ["%s", "%s"];
panels().concat(desktops()).forEach(function(c) {
  c.widgets("org.kde.plasma.kickoff").forEach(function(w) {
    w.currentConfigGroup = ["General"];
    var icon = String(w.readConfig("icon", ""));
    if (known.indexOf(icon) !== -1 && icon !== wanted) {
      w.writeConfig("icon", wanted);
    }
  });
});
print("dvilos-logo-ok");
""" % (repr(icon).replace("'", '"'), LIGHT_ICON, DARK_ICON)
    env = os.environ.copy()
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    env["XDG_RUNTIME_DIR"] = runtime
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={runtime}/bus")
    try:
        result = subprocess.run(
            [QDBUS, "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", script],
            env=env, text=True, capture_output=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and "dvilos-logo-ok" in result.stdout


def apply_offline(icon: str) -> None:
    path = config_home() / "plasma-org.kde.plasma.desktop-appletsrc"
    if not path.is_file():
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    kickoff_applets = set()
    header = ""
    for line in lines:
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            header = s
        elif s == "plugin=org.kde.plasma.kickoff" and header.startswith("[Containments]"):
            kickoff_applets.add(header)
    changed = False
    header = ""
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            header = s
            continue
        for applet in kickoff_applets:
            if header == applet + "[Configuration][General]" and s in (
                f"icon={LIGHT_ICON}", f"icon={DARK_ICON}"
            ) and s != f"icon={icon}":
                lines[i] = f"icon={icon}\n"
                changed = True
    if changed:
        path.write_text("".join(lines), encoding="utf-8")


def apply() -> None:
    icon = wanted_icon()
    if not apply_live(icon):
        apply_offline(icon)


def watched_files() -> list[Path]:
    cfg = config_home()
    return [cfg / "kdeglobals", cfg / "plasmarc"]


def stamp() -> tuple:
    out = []
    for p in watched_files():
        try:
            st = p.stat()
            out.append((st.st_mtime_ns, st.st_ino))
        except OSError:
            out.append(None)
    return tuple(out)


def main() -> int:
    if "--watch" not in sys.argv[1:]:
        apply()
        return 0
    last = None
    applied = None
    while True:
        now = stamp()
        icon = wanted_icon()
        if now != last or icon != applied:
            if apply_live(icon):
                applied = icon
            last = now
        time.sleep(2)


if __name__ == "__main__":
    sys.exit(main())
