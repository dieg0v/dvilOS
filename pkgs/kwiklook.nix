# KwikLook 0.9.0: Quick Look-style previews in Dolphin (Space opens the preview).
# License: GPL-2.0-or-later, with the Dolphin hook under GPL-3.0-or-later.
{ lib
, stdenv
, fetchFromGitHub
, cmake
, pkg-config
, qt6
, kdePackages
, libarchive
, libseccomp
}:

stdenv.mkDerivation {
  pname = "kwiklook";
  version = "0.9.0";

  src = fetchFromGitHub {
    owner = "strandzen";
    repo = "KwikLook";
    tag = "v0.9.0";
    hash = "sha256-fd4euyF6SgQlFPnY2MmHDtjTKHjaZ2zG2GLz2m4V1o8=";
  };

  patches = [
    ./kwiklook-columns.patch
  ];

  strictDeps = true;

  nativeBuildInputs = [
    cmake
    kdePackages.extra-cmake-modules
    pkg-config
    qt6.wrapQtAppsHook
  ];

  buildInputs = [
    qt6.qtbase
    qt6.qtdeclarative
    qt6.qtwebengine # Qt Pdf
    qt6.qtmultimedia
    qt6.qtsvg
    kdePackages.kconfig
    kdePackages.kcoreaddons
    kdePackages.kcrash
    kdePackages.ki18n
    kdePackages.kwindowsystem
    kdePackages.kio
    kdePackages.kservice
    kdePackages.purpose
    kdePackages.kfilemetadata
    kdePackages.kirigami
    kdePackages.kirigami-addons
    kdePackages.qqc2-desktop-style
    kdePackages.syntax-highlighting
    kdePackages.kcontacts
    kdePackages.kcalendarcore
    kdePackages.kimageformats
    libarchive
    libseccomp
  ];

  cmakeFlags = [
    "-DBUILD_TESTING=OFF"
  ];

  meta = {
    description = "Quick Look-style file preview for Dolphin on KDE Plasma 6 Wayland";
    homepage = "https://github.com/strandzen/KwikLook";
    license = with lib.licenses; [ gpl2Plus gpl3Plus ];
    platforms = lib.platforms.linux;
    mainProgram = "kwiklook";
  };
}
