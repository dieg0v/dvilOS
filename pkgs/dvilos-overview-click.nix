{ stdenv, cmake, pkg-config, kdePackages, qt6, wayland, libepoxy, libdrm, vulkan-loader }:

stdenv.mkDerivation {
  pname = "dvilos-overview-click";
  version = kdePackages.kwin.version;
  src = ../files/kwin-overview-click;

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

  postPatch = ''
    mkdir -p qml
    tar -xf ${kdePackages.kwin.src} --wildcards --strip-components=4 -C qml       '*/src/plugins/overview/Main.qml'       '*/src/plugins/overview/DesktopBar.qml'       '*/src/plugins/overview/DesktopView.qml'
    for f in Main.qml DesktopBar.qml DesktopView.qml; do
      test -f "qml/$f"
    done
    patch --batch --forward --fuzz=0 -d qml -p0 < desktopbar-single-click.patch
  '';

  dontWrapQtApps = true;
}
