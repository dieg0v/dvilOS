{ lib
, stdenvNoCC
, resvg
}:

stdenvNoCC.mkDerivation {
  pname = "dvilos-icons";
  version = "0.1.0";

  dontUnpack = true;
  nativeBuildInputs = [ resvg ];

  installPhase = ''
    runHook preInstall

    mkdir -p "$out/share/icons/hicolor/scalable/apps" "$out/share/pixmaps"
    install -m 0644 ${../files/dvilos-logo.svg} "$out/share/icons/hicolor/scalable/apps/dvilos.svg"
    install -m 0644 ${../files/dvilos-logo.svg} "$out/share/pixmaps/dvilos.svg"

    for sz in 16 22 24 32 48 64 128 256 512; do
      mkdir -p "$out/share/icons/hicolor/''${sz}x''${sz}/apps"
      resvg -w "$sz" -h "$sz" ${../files/dvilos-logo.svg} \
        "$out/share/icons/hicolor/''${sz}x''${sz}/apps/dvilos.png"
    done

    install -m 0644 "$out/share/icons/hicolor/256x256/apps/dvilos.png" "$out/share/pixmaps/dvilos.png"

    # Inverted logo (white disc, black dog) for dark panels and popups.
    install -m 0644 ${../files/dvilos-logo-dark.svg} "$out/share/icons/hicolor/scalable/apps/dvilos-dark.svg"
    for sz in 16 22 24 32 48 64 128 256 512; do
      resvg -w "$sz" -h "$sz" ${../files/dvilos-logo-dark.svg} \
        "$out/share/icons/hicolor/''${sz}x''${sz}/apps/dvilos-dark.png"
    done

    runHook postInstall
  '';

  meta = with lib; {
    description = "dvilOS brand icons (scalable SVG and sized PNGs)";
    platforms = platforms.linux;
  };
}
