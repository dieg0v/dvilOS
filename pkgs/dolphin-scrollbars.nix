{ lib, stdenv, cmake, qt6 }:

stdenv.mkDerivation {
  pname = "dvilos-dolphin-scrollbars";
  version = "1.0";
  src = ../files/dolphin-scrollbars;
  dontWrapQtApps = true;
  nativeBuildInputs = [ cmake ];
  buildInputs = [ qt6.qtbase ];
  installPhase = ''
    runHook preInstall
    mkdir -p $out/lib/qt-6/plugins/generic
    cp libdvilosdolphinsscrollbars.so $out/lib/qt-6/plugins/generic/
    runHook postInstall
  '';
}
