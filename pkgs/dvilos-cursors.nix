{ lib
, stdenvNoCC
, whitesur-cursors
, python3
, xcursorgen
}:

let
  pyEnv = python3.withPackages (ps: [ ps.pillow ]);
in
stdenvNoCC.mkDerivation {
  pname = "dvilos-cursors";
  version = "0.1.0";

  dontUnpack = true;
  nativeBuildInputs = [ pyEnv xcursorgen ];

  buildPhase = ''
    runHook preBuild
    mkdir -p build/frames
    python3 ${../files/make-hourglass-cursor.py} build/wait build/frames
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    themeDir="$out/share/icons/dvilOS-cursors"
    mkdir -p "$themeDir/cursors"

    # Symlink all base WhiteSur cursors so Wayland/KWin/GTK/XWayland resolve every shape
    for f in ${whitesur-cursors}/share/icons/WhiteSur-cursors/cursors/*; do
      name="$(basename "$f")"
      ln -s "$f" "$themeDir/cursors/$name"
    done

    # Replace all busy/loading cursors with our retro rotating hourglass
    rm -f \
      "$themeDir/cursors/wait" \
      "$themeDir/cursors/watch" \
      "$themeDir/cursors/progress" \
      "$themeDir/cursors/left_ptr_watch" \
      "$themeDir/cursors/half-busy" \
      "$themeDir/cursors/08e8e1c95fe2fc01f976f1e063a24ccd" \
      "$themeDir/cursors/3ecb610c1bf2410f44200f48c40d3599"

    install -m 0644 build/wait "$themeDir/cursors/wait"
    for alias in watch progress left_ptr_watch half-busy 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599; do
      ln -s wait "$themeDir/cursors/$alias"
    done

    cat > "$themeDir/index.theme" <<'EOF'
[Icon Theme]
Name=dvilOS Cursors
Comment=WhiteSur cursors with a retro rotating hourglass busy cursor
Inherits=WhiteSur-cursors,breeze_cursors
EOF
    runHook postInstall
  '';

  meta = with lib; {
    description = "dvilOS cursor theme inheriting WhiteSur with a retro rotating hourglass busy cursor";
    platforms = platforms.linux;
  };
}
