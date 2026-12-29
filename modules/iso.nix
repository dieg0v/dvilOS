{ config, lib, pkgs, modulesPath, ... }:

let
  dvilosVersion = lib.strings.trim (builtins.readFile ../VERSION);


  installer = pkgs.runCommand "dvilos-install" { nativeBuildInputs = [ pkgs.makeWrapper ]; } ''
    install -Dm0755 ${../files/dvilos-install.sh} $out/bin/dvilos-install
    patchShebangs $out/bin/dvilos-install
    wrapProgram $out/bin/dvilos-install \
      --prefix PATH : "${lib.makeBinPath [ pkgs.cryptsetup ]}" \
      --set DVILOS_ISO_VERSION "${dvilosVersion}" \
      --set DVILOS_ZONEINFO "${pkgs.tzdata}/share/zoneinfo" \
      --set DVILOS_LOCALES "${localesFile}" \
      --set DVILOS_XKB_RULES "${pkgs.xkeyboard_config}/share/X11/xkb/rules/evdev.lst"
  '';

  # Ship only the list of locale names, not the full glibc locale archive.
  localesFile = pkgs.runCommand "dvilos-supported-locales" { } ''
    cp ${pkgs.glibcLocales}/share/i18n/SUPPORTED $out
  '';

  installerDesktop = pkgs.runCommand "dvilos-install-desktop" { } ''
    mkdir -p $out/share/applications
    cat > $out/share/applications/dvilos-install.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Version=1.0
Name=Instalar dvilOS
Comment=Instalar dvilOS en el disco duro
Icon=dvilos
Exec=ghostty -e sudo dvilos-install
Terminal=false
Categories=System;
DESKTOP
    chmod 0755 $out/share/applications/dvilos-install.desktop
  '';
  storeDesktop = pkgs.runCommand "dvilos-store-desktop" { } ''
    mkdir -p $out/share/applications
    cat > $out/share/applications/org.dvilos.store.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Version=1.0
Name=dvilOS Store
Comment=Install, try, and manage dvilOS applications
Comment[es]=Instalar, probar y gestionar aplicaciones de dvilOS
Icon=system-software-install
Exec=dvilos-store
Terminal=false
Categories=System;PackageManager;
StartupWMClass=org.dvilos.store
DESKTOP
    chmod 0755 $out/share/applications/org.dvilos.store.desktop
  '';
  dvilosGrubTheme = pkgs.runCommand "dvilos-grub-theme" {
    nativeBuildInputs = [ pkgs.buildPackages.grub2_efi ];
  } ''
    mkdir -p $out
    cp -r ${../files/boot/grub-theme}/. $out/
    chmod -R u+w $out
    cp ${../files/boot/dvilos-grub-splash.png} $out/dvilos-grub-splash.png
    for size in 16 20; do
      grub-mkfont -s $size -o $out/dejavu-$size.pf2 \
        ${pkgs.dejavu_fonts.minimal}/share/fonts/truetype/DejaVuSans.ttf
    done
  '';

in
{
  imports = [
    (modulesPath + "/installer/cd-dvd/installation-cd-base.nix")
  ];

  # The full application set is installed only onto the target disk, if selected.
  disabledModules = [ ./apps.nix ];

  isoImage = {
    makeEfiBootable = true;
    makeUsbBootable = true;
    squashfsCompression = "zstd -Xcompression-level 15";
    # The installer uses this label to protect the Live USB from being erased.
    volumeID = lib.mkForce "DVILOS_LIVE";
    prependToMenuLabel = lib.mkForce "";
    appendToMenuLabel = lib.mkForce " Live";
    efiSplashImage = ../files/boot/dvilos-grub-splash.png;
    splashImage = ../files/boot/dvilos-syslinux-splash.png;
    # Replace the default NixOS theme, which would otherwise hide our splash.
    grubTheme = lib.mkForce dvilosGrubTheme;
    syslinuxTheme = lib.mkForce ''
      MENU TITLE ${config.system.nixos.distroName}
      MENU RESOLUTION 800 600
      MENU CLEAR
      MENU ROWS 6
      MENU CMDLINEROW -4
      MENU TIMEOUTROW -3
      MENU TABMSGROW  -2
      MENU HELPMSGROW -1
      MENU HELPMSGENDROW -1
      MENU MARGIN 0

      #                                FG:AARRGGBB  BG:AARRGGBB   shadow
      MENU COLOR BORDER       30;44      #00000000    #00000000   none
      MENU COLOR SCREEN       37;40      #FFFFFFFF    #0045596E   none
      MENU COLOR TABMSG       37;40      #FFFFFFFF    #00000000   none
      MENU COLOR TIMEOUT      1;37;40    #FFFFFFFF    #00000000   none
      MENU COLOR TIMEOUT_MSG  37;40      #FFFFFFFF    #00000000   none
      MENU COLOR CMDMARK      1;37;40    #FFFFFFFF    #00000000   none
      MENU COLOR CMDLINE      37;40      #FFFFFFFF    #00000000   none
      MENU COLOR TITLE        1;37;44    #00000000    #00000000   none
      MENU COLOR UNSEL        37;44      #FFFFFFFF    #00000000   none
      MENU COLOR SEL          7;37;40    #FFFFFFFF    #FF2E3E50   none
    '';
  };

  image.fileName = "dvilOS-${dvilosVersion}-x86_64.iso";
  boot.loader.systemd-boot.enable = lib.mkForce false;
  boot.loader.efi.canTouchEfiVariables = lib.mkForce false;
  # Menu timeout. The built ISO is post-processed to hide the GRUB and
  # syslinux menus; holding Shift during this time shows the menu.
  boot.loader.timeout = lib.mkForce 2;
  boot.loader.grub.memtest86.enable = lib.mkForce false;

  # The installer downloads the locked flake inputs; omit the extra Nixpkgs
  # channel and documentation to keep the Live ISO within GitHub's size limit.
  system.installer.channel.enable = false;
  installer.cloneConfig = false;
  documentation.enable = lib.mkForce false;
  documentation.nixos.enable = lib.mkForce false;
  boot.supportedFilesystems.zfs = lib.mkForce false;

  users.users.dvilos = {
    isNormalUser = true;
    description = "dvilOS Live";
    extraGroups = [ "wheel" "networkmanager" "video" "audio" ];
    initialHashedPassword = "";
  };
  security.sudo.wheelNeedsPassword = false;
  nix.settings.trusted-users = [ "dvilos" ];

  services.getty.autologinUser = lib.mkForce "dvilos";
  services.getty.helpLine = lib.mkForce ''
    Bienvenido a dvilOS Live.
    Para conectarte a una red Wi-Fi, ejecuta nmtui.
    Para instalar dvilOS en el disco, ejecuta sudo dvilos-install.
  '';

  services.displayManager.autoLogin = {
    enable = true;
    user = "dvilos";
  };
  services.displayManager.defaultSession = "plasma";
  systemd.services.display-manager = {
    after = [ "home-manager-dvilos.service" ];
    wants = [ "home-manager-dvilos.service" ];
  };

  # The Live session should not try to update itself.
  systemd.user.timers.dvilos-update-check.enable = lib.mkForce false;

  environment.etc."dvilos-live".text = "1\n";

  programs.firefox.enable = true;

  environment.systemPackages = with pkgs; [
    installer
    installerDesktop
    cryptsetup
    git
    parted
    gptfdisk
    dosfstools
    e2fsprogs
    networkmanager
    curl
    jq
    vim
    htop
    pciutils
    usbutils
  ];

  home-manager.users.dvilos = { config, lib, pkgs, ... }: {
    home.activation.dvilosInstallerShortcut =
      lib.hm.dag.entryAfter [ "writeBoundary" "seedCrystalDockConfig" ] ''
        run ${pkgs.coreutils}/bin/install -d -m 0755 "${config.home.homeDirectory}/Desktop"
        run ${pkgs.coreutils}/bin/install -m 0755 \
          ${installerDesktop}/share/applications/dvilos-install.desktop \
          "${config.home.homeDirectory}/Desktop/Instalar dvilOS.desktop"
        run ${pkgs.coreutils}/bin/install -m 0755 \
          ${storeDesktop}/share/applications/org.dvilos.store.desktop \
          "${config.home.homeDirectory}/Desktop/dvilOS Store.desktop"
        run ${pkgs.gnused}/bin/sed -i \
          's|^launchers=.*|launchers="org.kde.dolphin;firefox;org.dvilos.store;com.mitchellh.ghostty;dvilos-install;systemsettings"|' \
          "${config.xdg.configHome}/crystal-dock/KDE/panel_1.conf"
      '';
  };
}
