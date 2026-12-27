import gzip
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])

metadata_path = root / "metadata.json"
metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
plugin = metadata["KPlugin"]
plugin["Id"] = "dvilOS"
plugin["Name"] = "dvilOS"
plugin["Description"] = "dvilOS desktop theme with pure white opaque menus and popups"
plugin.pop("Name[zh_CN]", None)
plugin.pop("Description[zh_CN]", None)
metadata_path.write_text(json.dumps(metadata, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

desktop = root / "metadata.desktop"
lines = desktop.read_text(encoding="utf-8").splitlines()
lines = [
    "Name=dvilOS" if line == "Name=WhiteSur" else
    "X-KDE-PluginInfo-Name=dvilOS" if line == "X-KDE-PluginInfo-Name=WhiteSur" else line
    for line in lines
]
desktop.write_text("\n".join(lines) + "\n", encoding="utf-8")

def read(path):
    return gzip.decompress((root / path).read_bytes()).decode("utf-8")

def write(path, text):
    (root / path).write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))

# Pure white opaque popups with subtle borders. Preserve the original shadows.
dialog = read("dialogs/background.svgz")
old = "opacity:0.35;fill:#cccccc;fill-opacity:1"
assert dialog.count(old) == 6, dialog.count(old)
dialog = dialog.replace(old, "opacity:1;fill:#ffffff;fill-opacity:1")
assert dialog.count("opacity:0.35;fill:#ffffff") == 5
dialog = dialog.replace("opacity:0.35;fill:#ffffff", "opacity:1;fill:#d8d8dc")

# Reuse the dialog background so tooltips have the same outer border without inner seams.
tooltip = dialog

for prefix in ["", "translucent/", "opaque/", "solid/"]:
    write(prefix + "dialogs/background.svgz", dialog)
    write(prefix + "widgets/tooltip.svgz", tooltip)

# Keep the top bar translucent, but lighten it so dark text and icons remain readable.
for prefix in ["", "translucent/"]:
    path = prefix + "widgets/panel-background.svgz"
    panel = read(path)
    assert panel.count("opacity:0.35;fill:#ffffff") == 3
    panel = panel.replace("opacity:0.35;fill:#ffffff", "opacity:0.7;fill:#f5f5f7")
    write(path, panel)

for prefix in ["opaque/", "solid/"]:
    path = prefix + "widgets/panel-background.svgz"
    panel = read(path)
    assert panel.count('style="fill:#333333"') == 3
    write(path, panel.replace('style="fill:#333333"', 'style="fill:#ffffff"'))

# Fix menu, popup, and list item highlights on white (#ffffff) backgrounds.
# WhiteSur hardcoded translucent white (fill:#ffffff; opacity:0.15/0.2) for dark popups,
# which is invisible on light menus. Use crisp macOS blue (#007aff) highlights instead.
viewitem_path = root / "widgets/viewitem.svg"
viewitem = viewitem_path.read_text(encoding="utf-8")
hover_marker = 'id="hover-center"'
selhover_marker = 'id="selected+hover-center"'
hover_split = viewitem.rfind("<", 0, viewitem.index(hover_marker))
selhover_split = viewitem.rfind("<", 0, viewitem.index(selhover_marker))
part_selected = viewitem[:hover_split]
part_hover = viewitem[hover_split:selhover_split]
part_selhover = viewitem[selhover_split:]

old_vi_15 = "color:#3daee6;opacity:0.15;fill:#ffffff"
old_vi_20 = "color:#3daee6;opacity:0.2;fill:#ffffff"
assert part_selected.count(old_vi_15) == 9, part_selected.count(old_vi_15)
assert part_hover.count(old_vi_15) == 9, part_hover.count(old_vi_15)
assert part_selhover.count(old_vi_20) == 9, part_selhover.count(old_vi_20)

part_selected = part_selected.replace(old_vi_15, "color:#007aff;opacity:0.88;fill:#007aff")
part_hover = part_hover.replace(old_vi_15, "color:#007aff;opacity:0.22;fill:#007aff")
part_selhover = part_selhover.replace(old_vi_20, "color:#007aff;opacity:0.96;fill:#007aff")
viewitem_path.write_text(part_selected + part_hover + part_selhover, encoding="utf-8")

listitem_path = root / "widgets/listitem.svg"
listitem = listitem_path.read_text(encoding="utf-8")
old_li_15 = "color:#3daee9;opacity:0.15;fill:#ffffff"
old_li_20 = "color:#3daee9;opacity:0.2;fill:#ffffff"
assert listitem.count(old_li_15) == 9, listitem.count(old_li_15)
assert listitem.count(old_li_20) == 9, listitem.count(old_li_20)
listitem = listitem.replace(old_li_15, "color:#007aff;opacity:0.22;fill:#007aff")
listitem = listitem.replace(old_li_20, "color:#007aff;opacity:0.35;fill:#007aff")
listitem_path.write_text(listitem, encoding="utf-8")

menubar = read("widgets/menubaritem.svgz")
menubar = menubar.replace('class="ColorScheme-Text"', 'class="ColorScheme-Highlight"')
menubar = menubar.replace('style="opacity:0.15"', 'style="opacity:0.22"')
menubar = menubar.replace('style="opacity:0.25"', 'style="opacity:0.35"')
write("widgets/menubaritem.svgz", menubar)

# White Plasma menus and popups; light complementary colors only on dark system screens.
colors = Path(sys.argv[2]).read_text(encoding="utf-8")
out = []
group = ""
for line in colors.splitlines():
    if line.startswith("["):
        group = line
    elif "=" in line:
        key, value = line.split("=", 1)
        if group == "[Colors:Window]" and key == "BackgroundNormal":
            line = key + "=255,255,255"
        elif group in ("[Colors:Header]", "[Colors:Header][Inactive]") and key == "BackgroundNormal":
            line = key + "=255,255,255"
        elif group == "[Colors:Complementary]":
            # Logout, restart and lock screens use a dark background.
            complementary = {
                "BackgroundNormal": "32,32,36",
                "BackgroundAlternate": "44,44,48",
                "ForegroundNormal": "255,255,255",
                "ForegroundActive": "255,255,255",
                "ForegroundInactive": "210,210,215",
                "ForegroundLink": "140,195,255",
                "ForegroundVisited": "210,210,215",
            }
            if key in complementary:
                line = key + "=" + complementary[key]
    out.append(line)

for path in ["colors", "solid/colors"]:
    (root / path).write_text("\n".join(out) + "\n", encoding="utf-8")
