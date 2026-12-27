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
plugin["Description"] = "dvilOS desktop theme with opaque menus and popups"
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

# WhiteSur's Plasma theme uses white text, so opaque popups use its dark
# opaque background color. Preserve the original shadows and edge highlights.
dialog = read("dialogs/background.svgz")
old = "opacity:0.35;fill:#cccccc;fill-opacity:1"
assert dialog.count(old) == 6, dialog.count(old)
dialog = dialog.replace(old, "opacity:1;fill:#333333;fill-opacity:1")

tooltip = read("widgets/tooltip.svgz")
old1 = "opacity:0.65;fill:#242424;fill-opacity:1"
old2 = "fill:#242424;opacity:0.65;fill-opacity:1"
assert tooltip.count(old1) == 5, tooltip.count(old1)
assert tooltip.count(old2) == 1, tooltip.count(old2)
tooltip = tooltip.replace(old1, "opacity:1;fill:#333333;fill-opacity:1")
tooltip = tooltip.replace(old2, "fill:#333333;opacity:1;fill-opacity:1")

for prefix in ["", "translucent/", "opaque/", "solid/"]:
    write(prefix + "dialogs/background.svgz", dialog)
    write(prefix + "widgets/tooltip.svgz", tooltip)
