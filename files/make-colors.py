import sys

src, dst = sys.argv[1:]

def rgb(h):
    h = h.lstrip("#")
    return ",".join(str(int(h[i:i+2], 16)) for i in (0, 2, 4))

white = rgb("ffffff")
gray = rgb("ececef")
light = rgb("f5f5f7")
dark = rgb("1d1d1f")
blue = rgb("007aff")

changes = {
    "[Colors:View]": {"BackgroundNormal": white, "BackgroundAlternate": light},
    "[Colors:Window]": {"BackgroundNormal": gray, "BackgroundAlternate": light},
    "[Colors:Header]": {"BackgroundNormal": gray, "BackgroundAlternate": light},
    "[Colors:Header][Inactive]": {"BackgroundNormal": light, "BackgroundAlternate": gray},
    "[Colors:Button]": {"BackgroundNormal": white, "BackgroundAlternate": light},
    "[Colors:Tooltip]": {"BackgroundNormal": light, "BackgroundAlternate": gray},
    "[Colors:Selection]": {
        "BackgroundNormal": blue,
        "BackgroundAlternate": blue,
        "ForegroundNormal": white,
        "ForegroundActive": white,
        "ForegroundInactive": white,
        "ForegroundLink": white,
        "ForegroundVisited": white,
        "DecorationFocus": blue,
        "DecorationHover": blue,
    },
    "[General]": {"ColorScheme": "dvilOSLight", "Name": "dvilOSLight"},
    "[WM]": {
        "activeBackground": gray,
        "activeBlend": gray,
        "activeForeground": dark,
        "inactiveBackground": light,
        "inactiveBlend": light,
    },
}

out = []
group = None
for line in open(src, encoding="utf-8"):
    line = line.rstrip("\n")
    if line.startswith("["):
        group = line
    elif "=" in line:
        key = line.split("=", 1)[0]
        value = None
        if group in changes and key in changes[group]:
            value = changes[group][key]
        elif group and group.startswith("[Colors:") and group not in ("[Colors:Complementary]", "[Colors:Selection]"):
            if key == "ForegroundNormal":
                value = dark
            elif key in ("DecorationFocus", "DecorationHover", "ForegroundActive", "ForegroundLink"):
                value = blue
        if value is not None:
            line = key + "=" + value
    out.append(line)

with open(dst, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
