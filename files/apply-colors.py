import os
import sys

scheme, target = sys.argv[1:]

updates = {}
group = ""
for raw in open(scheme, encoding="utf-8"):
    line = raw.rstrip("\n")
    if line.startswith("[") and line.endswith("]"):
        group = line
    elif "=" in line and (group.startswith("[Color") or group == "[WM]"):
        key, value = line.split("=", 1)
        updates.setdefault(group, {})[key] = value

updates.setdefault("[General]", {})["ColorScheme"] = "dvilOSLight"
remove = {
    "[General]": {"ColorSchemeHash", "AccentColor", "LastUsedCustomAccentColor"},
}

lines = open(target, encoding="utf-8").read().splitlines() if os.path.exists(target) else []


def general(path):
    values, g = {}, ""
    if os.path.exists(path):
        for raw in open(path, encoding="utf-8"):
            line = raw.strip()
            if line.startswith("[") and line.endswith("]"):
                g = line
            elif g == "[General]" and "=" in line:
                k, v = line.split("=", 1)
                values[k] = v
    return values


# Keep a color scheme or accent color the user picked in System Settings.
# Global themes store their default scheme in kdedefaults/kdeglobals.
current = general(target)
fallback = general(os.path.join(os.path.dirname(target), "kdedefaults", "kdeglobals"))
active = current.get("ColorScheme") or fallback.get("ColorScheme")
if (active and active != "dvilOSLight") or "AccentColor" in current:
    sys.exit(0)

out = []
pending = {g: dict(v) for g, v in updates.items()}

def flush(g):
    if g in pending:
        for k, v in pending.pop(g).items():
            out.append(k + "=" + v)

group = ""
for line in lines:
    if line.startswith("[") and line.endswith("]"):
        flush(group)
        group = line
        out.append(line)
        continue
    if "=" in line:
        key = line.split("=", 1)[0]
        if key in remove.get(group, set()):
            continue
        if group in updates and key in updates[group]:
            line = key + "=" + updates[group][key]
            pending.get(group, {}).pop(key, None)
    out.append(line)

flush(group)
for g in list(pending):
    out.append(g)
    flush(g)

os.makedirs(os.path.dirname(target), exist_ok=True)
tmp = target + ".dvilos-tmp"
with open(tmp, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
os.chmod(tmp, 0o600)
os.replace(tmp, target)
