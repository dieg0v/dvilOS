#!/usr/bin/env python3
"""Non-destructive, idempotent repair & one-time migration for Plasma appletsrc.

Never deletes plasma-org.kde.plasma.desktop-appletsrc and never overwrites
user customizations (clock format, desktop icon positions, custom wallpaper).
"""

import os
import re
import sys
from pathlib import Path


def parse_ini_sections(text: str):
    """Parse INI file preserving order, comments, and exact formatting."""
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
                in_activities = (s == "[activities]")
                continue
            if in_activities and "=" in s:
                aid = s.split("=", 1)[0].strip()
                if re.fullmatch(r"[0-9a-fA-F-]{36}", aid):
                    return aid
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", appletsrc_text)
    if m:
        return m.group(1)
    return ""


def main() -> int:
    config_dir = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    state_dir = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "dvilos"
    appletsrc = config_dir / "plasma-org.kde.plasma.desktop-appletsrc"

    if not appletsrc.is_file():
        return 0

    text = appletsrc.read_text(encoding="utf-8", errors="replace")
    sections = parse_ini_sections(text)
    changed = False

    header_idx = {h: i for i, (h, _) in enumerate(sections) if h is not None}

    # 1. Repair broken [Containments][1] caused by old plasma-manager rm bug:
    # Only runs if [Containments][1] exists (or its wallpaper section exists)
    # AND lacks plugin= or wallpaperplugin=. Never overrides a valid wallpaper.
    c1_header = "[Containments][1]"
    c1_wp_header = "[Containments][1][Wallpaper][org.kde.color][General]"
    has_c1 = c1_header in header_idx
    has_c1_wp = c1_wp_header in header_idx

    if has_c1 or has_c1_wp:
        if not has_c1:
            sections.insert(1, (c1_header, ["\n"]))
            header_idx = {h: i for i, (h, _) in enumerate(sections) if h is not None}
        _, c1_lines = sections[header_idx[c1_header]]
        c1_kv = get_kv(c1_lines)
        if "plugin" not in c1_kv or "wallpaperplugin" not in c1_kv:
            activity_id = find_activity_id(config_dir, text)
            defaults = [
                ("activityId", activity_id),
                ("formfactor", "0"),
                ("immutability", "1"),
                ("lastScreen", "0"),
                ("location", "0"),
                ("plugin", "org.kde.plasma.folder"),
                ("wallpaperplugin", "org.kde.color"),
            ]
            for k, v in defaults:
                if k not in c1_kv:
                    set_kv(c1_lines, k, v)
                    changed = True
            if not has_c1_wp:
                sections.insert(
                    header_idx[c1_header] + 1,
                    (c1_wp_header, ["Color=69,89,110\n", "\n"]),
                )
                header_idx = {h: i for i, (h, _) in enumerate(sections) if h is not None}
                changed = True
            else:
                _, wp_lines = sections[header_idx[c1_wp_header]]
                if "Color" not in get_kv(wp_lines):
                    set_kv(wp_lines, "Color", "69,89,110")
                    changed = True

    # 2. One-time migration of Kickoff icon from old 0.1.0 default to dvilos
    state_dir.mkdir(parents=True, exist_ok=True)
    kickoff_marker = state_dir / "migrated-kickoff-dvilos-v1"
    if not kickoff_marker.exists():
        kickoff_prefixes = []
        for h, lines in sections:
            if h and re.fullmatch(r"\[Containments\]\[\d+\]\[Applets\]\[\d+\]", h):
                kv = get_kv(lines)
                if kv.get("plugin") == "org.kde.plasma.kickoff":
                    kickoff_prefixes.append(h)

        for prefix in kickoff_prefixes:
            gen_header = f"{prefix}[Configuration][General]"
            if gen_header in header_idx:
                _, gen_lines = sections[header_idx[gen_header]]
                kv = get_kv(gen_lines)
                cur_icon = kv.get("icon", "")
                if cur_icon in ("", "view-grid-symbolic", "start-here-kde"):
                    set_kv(gen_lines, "icon", "dvilos")
                    changed = True
            else:
                idx = header_idx[prefix]
                sections.insert(idx + 1, (gen_header, ["icon=dvilos\n", "\n"]))
                header_idx = {h: i for i, (h, _) in enumerate(sections) if h is not None}
                changed = True

        kickoff_marker.write_text("migrated\n", encoding="utf-8")

    if changed:
        tmp = appletsrc.with_suffix(".tmp")
        tmp.write_text(serialize_ini_sections(sections), encoding="utf-8")
        os.replace(tmp, appletsrc)

    return 0


if __name__ == "__main__":
    sys.exit(main())
