#!/usr/bin/env python3
"""Non-destructive, idempotent repair and one-time migrations for Plasma.

Running Plasma sessions are changed through D-Bus so plasmashell cannot
overwrite the migration with its in-memory configuration when it exits.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

OLD_ICONS = ("", "view-grid-symbolic", "start-here-kde")


def parse_ini_sections(text: str):
    sections = []
    current_header = None
    current_lines = []
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            sections.append((current_header, current_lines))
            current_header = stripped
            current_lines = []
        else:
            current_lines.append(line)
    sections.append((current_header, current_lines))
    return sections


def serialize_ini_sections(sections) -> str:
    out = []
    for header, lines in sections:
        if header is not None:
            out.append(header + "\n")
        out.extend(lines)
    return "".join(out)


def get_kv(lines):
    kv = {}
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        kv[k.strip()] = v.strip()
    return kv


def set_kv(lines, key: str, value: str):
    prefix = f"{key}="
    for i, line in enumerate(lines):
        if line.startswith(prefix):
            lines[i] = f"{key}={value}\n"
            return
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    insert_at = len(lines)
    while insert_at > 0 and lines[insert_at - 1].strip() == "":
        insert_at -= 1
    lines.insert(insert_at, f"{key}={value}\n")


def find_activity_id(config_dir: Path, appletsrc_text: str) -> str:
    kact = config_dir / "kactivitymanagerdrc"
    if kact.is_file():
        in_activities = False
        for line in kact.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                in_activities = s == "[activities]"
                continue
            if in_activities and "=" in s:
                aid = s.split("=", 1)[0].strip()
                if re.fullmatch(r"[0-9a-fA-F-]{36}", aid):
                    return aid
    m = re.search(
        r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})",
        appletsrc_text,
    )
    return m.group(1) if m else ""


def plasma_running() -> bool:
    uid = os.getuid()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid == uid and (proc / "comm").read_text().strip() in (
                "plasmashell",
                ".plasmashell-wr",
            ):
                return True
        except OSError:
            continue
    return False


def migrate_live(kickoff: bool, desktop: bool, clock: bool = False, mac_clock: bool = False) -> bool:
    script = """
var migrateKickoff = %s;
var migrateDesktop = %s;
var migrateClock = %s;
var migrateMacClock = %s;
var oldIcons = %s;
var ok = true;
if (migrateKickoff) {
  panels().concat(desktops()).forEach(function(c) {
    c.widgets("org.kde.plasma.kickoff").forEach(function(w) {
      w.currentConfigGroup = ["General"];
      var icon = String(w.readConfig("icon", ""));
      if (oldIcons.indexOf(icon) !== -1) {
        w.writeConfig("icon", "dvilos");
        if (String(w.readConfig("icon", "")) !== "dvilos") ok = false;
      }
    });
  });
}
if (migrateDesktop) {
  desktops().forEach(function(d) {
    if (d.type !== "org.kde.plasma.folder") return;
    d.currentConfigGroup = ["General"];
    var mode = String(d.readConfig("sortMode", ""));
    if (mode === "" || mode === "0") {
      d.writeConfig("sortMode", -1);
      if (String(d.readConfig("sortMode", "")) !== "-1") ok = false;
    }
  });
}
if (migrateClock) {
  panels().concat(desktops()).forEach(function(c) {
    c.widgets("org.kde.plasma.digitalclock").forEach(function(w) {
      w.currentConfigGroup = ["Appearance"];
      w.writeConfig("showDate", false);
      if (String(w.readConfig("showDate", "true")) !== "false") ok = false;
    });
  });
}
if (migrateMacClock) {
  panels().concat(desktops()).forEach(function(c) {
    c.widgets("org.kde.plasma.digitalclock").forEach(function(w) {
      w.currentConfigGroup = ["Appearance"];
      w.writeConfig("showDate", true);
      w.writeConfig("dateFormat", "custom");
      w.writeConfig("customDateFormat", "ddd d MMM");
      w.writeConfig("dateDisplayFormat", 1);
      w.writeConfig("autoFontAndSize", false);
      w.writeConfig("fontFamily", "Inter");
      w.writeConfig("fontWeight", 400);
      w.writeConfig("fontSize", 8);
      if (String(w.readConfig("showDate", "false")) !== "true") ok = false;
      w.currentConfigGroup = [];
      w.writeConfig("popupWidth", 396);
      w.writeConfig("popupHeight", 450);
    });
  });
}
print(ok ? "dvilos-migration-ok" : "dvilos-migration-failed");
""" % (
        json.dumps(kickoff),
        json.dumps(desktop),
        json.dumps(clock),
        json.dumps(mac_clock),
        json.dumps(list(OLD_ICONS)),
    )

    env = os.environ.copy()
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    env["XDG_RUNTIME_DIR"] = runtime
    if not env.get("DBUS_SESSION_BUS_ADDRESS"):
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime}/bus"
    qdbus = os.environ.get("DVILOS_QDBUS") or shutil.which("qdbus") or "qdbus"
    try:
        result = subprocess.run(
            [
                qdbus,
                "org.kde.plasmashell",
                "/PlasmaShell",
                "org.kde.PlasmaShell.evaluateScript",
                script,
            ],
            env=env,
            text=True,
            capture_output=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"dvilOS: Plasma migration deferred: {exc}", file=sys.stderr)
        return False
    if result.returncode == 0 and "dvilos-migration-ok" in result.stdout:
        return True
    print(
        "dvilOS: Plasma migration deferred: "
        + (result.stderr.strip() or result.stdout.strip() or "no response"),
        file=sys.stderr,
    )
    return False


def main() -> int:
    config_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    state_dir = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "dvilos"
    appletsrc = config_dir / "plasma-org.kde.plasma.desktop-appletsrc"

    if not appletsrc.is_file():
        return 0

    state_dir.mkdir(parents=True, exist_ok=True)
    # v1 could mark the icon migration complete before plasmashell overwrote it.
    kickoff_marker = state_dir / "migrated-kickoff-dvilos-v2"
    desktop_marker = state_dir / "migrated-desktop-manual-v1"
    kickoff = not kickoff_marker.exists()
    desktop = not desktop_marker.exists()
    clock_marker = state_dir / "migrated-clock-hide-date-v1"
    clock = not clock_marker.exists()
    # Applied after the older hide-date migration (same run if both are pending),
    # so that one cannot undo it.
    mac_clock_marker = state_dir / "migrated-clock-mac-date-v1"
    mac_clock = not mac_clock_marker.exists()

    def finish():
        if kickoff:
            kickoff_marker.write_text("migrated\n", encoding="utf-8")
        if desktop:
            desktop_marker.write_text("migrated\n", encoding="utf-8")
        if clock:
            clock_marker.write_text("migrated\n", encoding="utf-8")
        if mac_clock:
            mac_clock_marker.write_text("migrated\n", encoding="utf-8")

    if plasma_running():
        if not kickoff and not desktop and not clock and not mac_clock:
            return 0
        if migrate_live(kickoff, desktop, clock, mac_clock):
            finish()
        return 0

    text = appletsrc.read_text(encoding="utf-8", errors="replace")
    sections = parse_ini_sections(text)
    changed = False

    def index():
        return {h: i for i, (h, _) in enumerate(sections) if h is not None}

    def section(header):
        nonlocal changed
        idx = index()
        if header not in idx:
            sections.append((header, ["\n"]))
            changed = True
            idx = index()
        return sections[idx[header]][1]

    def update(header, key, value):
        nonlocal changed
        set_kv(section(header), key, value)
        changed = True

    # Repair a desktop containment damaged by the old plasma-manager reset.
    headers = index()
    c1 = "[Containments][1]"
    c1_wp = "[Containments][1][Wallpaper][org.kde.color][General]"
    if c1 in headers or c1_wp in headers:
        c1_kv = get_kv(sections[headers[c1]][1]) if c1 in headers else {}
        if "plugin" not in c1_kv or "wallpaperplugin" not in c1_kv:
            defaults = [
                ("activityId", find_activity_id(config_dir, text)),
                ("formfactor", "0"),
                ("immutability", "1"),
                ("lastScreen", "0"),
                ("location", "0"),
                ("plugin", "org.kde.plasma.folder"),
                ("wallpaperplugin", "org.kde.color"),
            ]
            for k, value in defaults:
                if k not in c1_kv:
                    update(c1, k, value)
            if "Color" not in get_kv(section(c1_wp)):
                update(c1_wp, "Color", "69,89,110")

    for header, lines in list(sections):
        if not header:
            continue
        kv = get_kv(lines)
        if (clock or mac_clock) and re.fullmatch(r"\[Containments\]\[\d+\](?:\[Applets\]\[\d+\])+", header) and kv.get("plugin") == "org.kde.plasma.digitalclock":
            appearance = header + "[Configuration][Appearance]"
            idx = index()
            current = get_kv(sections[idx[appearance]][1]).get("showDate", "") if appearance in idx else ""
            if clock and current != "false":
                update(appearance, "showDate", "false")
            if mac_clock:
                for key, value in (
                    ("showDate", "true"),
                    ("dateFormat", "custom"),
                    ("customDateFormat", "ddd d MMM"),
                    ("dateDisplayFormat", "1"),
                    ("autoFontAndSize", "false"),
                    ("fontFamily", "Inter"),
                    ("fontWeight", "400"),
                    ("fontSize", "8"),
                ):
                    update(appearance, key, value)
                popup = header + "[Configuration]"
                update(popup, "popupWidth", "396")
                update(popup, "popupHeight", "450")
        if kickoff and re.fullmatch(r"\[Containments\]\[\d+\]\[Applets\]\[\d+\]", header):
            if kv.get("plugin") == "org.kde.plasma.kickoff":
                gen = header + "[Configuration][General]"
                idx = index()
                current = get_kv(sections[idx[gen]][1]).get("icon", "") if gen in idx else ""
                if current in OLD_ICONS:
                    update(gen, "icon", "dvilos")
        elif desktop and re.fullmatch(r"\[Containments\]\[\d+\]", header):
            if kv.get("plugin") == "org.kde.plasma.folder":
                gen = header + "[General]"
                idx = index()
                mode = get_kv(sections[idx[gen]][1]).get("sortMode", "") if gen in idx else ""
                # Plasma's Folder View enables manual positioning only for -1.
                # The desktop containment's default of 0 sorts icons by name.
                if mode in ("", "0"):
                    update(gen, "sortMode", "-1")

    if changed:
        # If Plasma started in the meantime, leave the migration for the live service.
        if plasma_running():
            return 0
        fd, tmp = tempfile.mkstemp(prefix=".dvilos-appletsrc-", dir=str(appletsrc.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(serialize_ini_sections(sections))
            os.chmod(tmp, appletsrc.stat().st_mode & 0o777)
            os.replace(tmp, appletsrc)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    finish()
    return 0


if __name__ == "__main__":
    sys.exit(main())
