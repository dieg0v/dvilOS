{ lib, stdenvNoCC, python3, qt6, makeWrapper, nix, nixos-rebuild, coreutils }:

let
  pythonEnv = python3.withPackages (ps: [ ps.pyqt6 ]);
in
stdenvNoCC.mkDerivation {
  pname = "dvilos-store";
  version = "1.1.0";

  src = ../files/dvilos-store;

  nativeBuildInputs = [
    makeWrapper
    qt6.wrapQtAppsHook
  ];

  buildInputs = [
    qt6.qtbase
    qt6.qtwayland
  ];

  dontConfigure = true;
  dontBuild = true;
  dontWrapQtApps = true;

  installPhase = ''
    runHook preInstall

    install -Dm0644 catalog.json $out/share/dvilos-store/catalog.json
    install -Dm0644 dvilos_store_pins.py $out/libexec/dvilos-store/dvilos_store_pins.py
    install -Dm0755 dvilos-store.py $out/libexec/dvilos-store/dvilos-store.py
    install -Dm0755 dvilos-store-apply.py $out/libexec/dvilos-store/dvilos-store-apply.py

    mkdir -p $out/bin
    makeWrapper ${pythonEnv}/bin/python3 $out/bin/dvilos-store \
      --add-flags "$out/libexec/dvilos-store/dvilos-store.py" \
      --set DVILOS_STORE_FALLBACK_CATALOG "$out/share/dvilos-store/catalog.json" \
      --prefix PATH : "/run/wrappers/bin:${lib.makeBinPath [ nix coreutils ]}" \
      "''${qtWrapperArgs[@]}"

    makeWrapper ${pythonEnv}/bin/python3 $out/bin/dvilos-store-apply \
      --add-flags "$out/libexec/dvilos-store/dvilos-store-apply.py" \
      --prefix PATH : "/run/wrappers/bin:/run/current-system/sw/bin:${lib.makeBinPath [ nix nixos-rebuild coreutils ]}"

    mkdir -p $out/share/applications
    cat > $out/share/applications/org.dvilos.store.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Version=1.0
Name=dvilOS Store
GenericName=Application Store
GenericName[es]=Tienda de aplicaciones
Comment=Install, try, and manage dvilOS applications
Comment[es]=Instalar, probar y gestionar aplicaciones de dvilOS
Icon=system-software-install
Exec=dvilos-store
Terminal=false
Categories=System;PackageManager;
StartupWMClass=org.dvilos.store
DESKTOP

    mkdir -p $out/share/polkit-1/actions
    cat > $out/share/polkit-1/actions/org.dvilos.store.policy <<'POLICY'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC
 "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>dvilOS</vendor>
  <vendor_url>https://github.com/dieg0v/dvilOS</vendor_url>
  <action id="org.dvilos.store.apply">
    <description>Apply application changes in dvilOS Store</description>
    <description xml:lang="es">Aplicar cambios de aplicaciones en dvilOS Store</description>
    <message>Authorization is required to install, remove, or update applications in dvilOS.</message>
    <message xml:lang="es">Se requiere autorización para instalar, quitar o actualizar aplicaciones en dvilOS.</message>
    <icon_name>system-software-install</icon_name>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/run/current-system/sw/bin/dvilos-store-apply</annotate>
    <annotate key="org.freedesktop.policykit.exec.allow_gui">true</annotate>
  </action>
</policyconfig>
POLICY

    runHook postInstall
  '';

  meta = with lib; {
    description = "dvilOS Store — Minimal Qt6 application store for dvilOS";
    license = licenses.mit;
    platforms = platforms.linux;
    mainProgram = "dvilos-store";
  };
}
