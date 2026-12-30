# Lightweight Plasma Folder View override that opens KwikLook on Space for
# selected desktop files without rebuilding plasma-desktop.
{ lib
, stdenv
, cmake
, python3
, qt6
, kdePackages
}:

stdenv.mkDerivation {
  pname = "kwiklook-folderview";
  version = "0.9.0";

  src = ../files/kwiklook-folderview;

  dontWrapQtApps = true;

  nativeBuildInputs = [
    cmake
    python3
  ];

  buildInputs = [
    qt6.qtbase
    qt6.qtdeclarative
    kdePackages.kwindowsystem
  ];

  installPhase = ''
    runHook preInstall

    plasmoids="$out/share/plasma/plasmoids"
    mkdir -p "$plasmoids"
    cp -r ${kdePackages.plasma-desktop}/share/plasma/plasmoids/org.kde.desktopcontainment "$plasmoids/"
    cp -r ${kdePackages.plasma-desktop}/share/plasma/plasmoids/org.kde.plasma.folder "$plasmoids/"
    chmod -R u+w "$plasmoids"

    ui="$plasmoids/org.kde.desktopcontainment/contents/ui"
    mkdir -p "$ui/kwiklook"
    cp libkwiklookfolderviewplugin.so "$ui/kwiklook/"
    cat > "$ui/kwiklook/qmldir" <<'QMLDIR'
plugin kwiklookfolderviewplugin
classname KwikLookFolderViewPlugin
QMLDIR

    python3 -B - "$ui/FolderView.qml" <<'PY'
import pathlib, sys

path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")

anchor = 'import "code/FolderTools.js" as FolderTools\n'
press = '                Keys.onPressed: event => {\n'

if text.count(anchor) != 1 or text.count(press) != 1:
    raise SystemExit("FolderView.qml layout changed; update kwiklook-folderview patch")

text = text.replace(anchor, anchor + 'import "kwiklook" as KwikLook\n', 1)
text = text.replace(press, """                KwikLook.Launcher { id: kwikLookLauncher }

""" + press + """                    if (event.key === Qt.Key_Space && event.modifiers === Qt.NoModifier
                            && root.isContainment && gridView.isRootView && gridView.activeFocus
                            && (!main.editor || !main.editor.targetItem) && !main.dragging
                            && main.searchString === "" && dir.hasSelection()) {
                        if (event.isAutoRepeat || kwikLookLauncher.preview(dir)) {
                            event.accepted = true;
                            return;
                        }
                    }
""", 1)
previews = '            previewPlugins: Plasmoid.configuration.previewPlugins\n'
if text.count(previews) != 1:
    raise SystemExit("FolderView.qml preview settings changed; update folder preview patch")

text = text.replace(previews, """            previewPlugins: {
                const selected = Array.from(dvilosPreviewPlugins.checkedPlugins || []);
                const filtered = selected.filter(plugin => plugin !== "directorythumbnail");
                return filtered.length > 0 ? filtered : ["dvilos-no-preview-plugins"];
            }
""", 1)

model = '        Folder.FolderModel {\n            id: dir\n'
if text.count(model) != 1:
    raise SystemExit("FolderView.qml model changed; update folder preview patch")
text = text.replace(model, """        Folder.PreviewPluginsModel {
            id: dvilosPreviewPlugins
            checkedPlugins: Plasmoid.configuration.previewPlugins
        }

""" + model, 1)

path.write_text(text, encoding="utf-8")
PY

    runHook postInstall
  '';

  meta = {
    description = "Plasma Folder View Space preview integration for KwikLook";
    license = lib.licenses.gpl2Plus;
    platforms = lib.platforms.linux;
  };
}
