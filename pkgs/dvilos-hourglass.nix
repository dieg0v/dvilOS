{ stdenv, cmake, pkg-config, kdePackages, qt6, wayland, libepoxy, libdrm, vulkan-loader }:

stdenv.mkDerivation {
  pname = "dvilos-hourglass";
  version = kdePackages.kwin.version;
  src = ../files/kwin-hourglass;

  nativeBuildInputs = [ cmake kdePackages.extra-cmake-modules pkg-config qt6.wrapQtAppsHook ];
  buildInputs = [
    kdePackages.kwin
    kdePackages.kconfig
    kdePackages.kcoreaddons
    kdePackages.kwindowsystem
    qt6.qtbase
    qt6.qtdeclarative
    wayland
    libepoxy
    libdrm
    vulkan-loader
  ];

  dontWrapQtApps = true;
}
