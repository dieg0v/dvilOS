{ lib, pkgs, ... }:

let
  dvilosHourglass = pkgs.callPackage ../pkgs/dvilos-hourglass.nix { };
  dvilosOverviewClick = pkgs.callPackage ../pkgs/dvilos-overview-click.nix { };
  dvilosCursors = pkgs.callPackage ../pkgs/dvilos-cursors.nix { };
  dvilosIcons = pkgs.callPackage ../pkgs/dvilos-icons.nix { };

  # Minimal SDDM login: Breeze layout on a solid #45596e background, no image
  sddmTheme = pkgs.runCommand "dvilos-sddm-theme" { } ''
    mkdir -p $out/share/sddm/themes
    cp -rL ${pkgs.kdePackages.plasma-desktop}/share/sddm/themes/breeze $out/share/sddm/themes/dvilos
    chmod -R u+w $out/share/sddm/themes/dvilos
    rm -f $out/share/sddm/themes/dvilos/theme.conf.user
    cat > $out/share/sddm/themes/dvilos/theme.conf <<'THEMECONF'
[General]
showlogo=hidden
showClock=false
type=color
color=#45596e
background=
needsFullUserModel=false
THEMECONF
  '';

  disableFolderPreviews = pkgs.writers.writePython3 "dvilos-disable-folder-previews"
    { } (builtins.readFile ../files/disable-folder-previews.py);

  initDolphinSidebar = pkgs.writers.writePython3 "dvilos-init-dolphin-sidebar"
    { } (builtins.readFile ../files/init-dolphin-sidebar.py);

  dolphinScrollbars = pkgs.callPackage ../pkgs/dolphin-scrollbars.nix { };

  # Dolphin columns background follows the active color scheme (white in dvilOSLight)
  dolphinStyled = lib.hiPrio (pkgs.symlinkJoin {
    name = "dolphin-${pkgs.kdePackages.dolphin.version}-white-columns";
    paths = [ pkgs.kdePackages.dolphin ];
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      rm $out/bin/dolphin
      makeWrapper ${pkgs.kdePackages.dolphin}/bin/dolphin $out/bin/dolphin \
        --run "${disableFolderPreviews}" \
        --run "${initDolphinSidebar}" \
        --suffix QT_PLUGIN_PATH : "${dolphinScrollbars}/lib/qt-6/plugins" \
        --set DVILOS_SCROLLBAR_PLUGIN_PATH "${dolphinScrollbars}/lib/qt-6/plugins" \
        --add-flag "-plugin" \
        --add-flag "dvilos-dolphin-scrollbars" \
        --add-flags "-stylesheet ${../files/dolphin.qss}"

      for f in $out/share/applications/*.desktop; do
        [ -e "$f" ] || continue
        target=$(readlink -f "$f")
        rm "$f"
        sed -e "s|^Exec=${pkgs.kdePackages.dolphin}/bin/dolphin|Exec=$out/bin/dolphin|" \
            -e "s|^Exec=dolphin|Exec=$out/bin/dolphin|" \
            "$target" > "$f"
      done

      for f in $out/share/dbus-1/services/*.service; do
        [ -e "$f" ] || continue
        target=$(readlink -f "$f")
        rm "$f"
        sed -e "s|^Exec=${pkgs.kdePackages.dolphin}/bin/dolphin|Exec=$out/bin/dolphin|" \
            -e "s|^Exec=dolphin|Exec=$out/bin/dolphin|" \
            "$target" > "$f"
      done
    '';
    meta = pkgs.kdePackages.dolphin.meta;
  });

  virtioGpuDetection = import ../pkgs/virtio-gpu-detection.nix pkgs;
  ghosttyLauncher = pkgs.writeShellScript "ghostty-dvilos" ''
    ${virtioGpuDetection}

    if [ "$virtio_gpu" = 1 ] && [ "$hardware_gpu" = 0 ]; then
      export LIBGL_ALWAYS_SOFTWARE=1
    fi

    exec ${pkgs.ghostty}/bin/ghostty "$@"
  '';

  # Ghostty with software OpenGL only on UTM virtio-gpu-gl: avoids EGL BadMatch on virgl.
  # The desktop file and D-Bus service are pointed at the wrapped binary so
  # launches from the dock, KRunner or D-Bus activation also use software GL.
  ghosttySoftware = pkgs.symlinkJoin {
    name = "ghostty-${pkgs.ghostty.version}-software-gl";
    paths = [ pkgs.ghostty ];
    postBuild = ''
      rm $out/bin/ghostty
      ln -s ${ghosttyLauncher} $out/bin/ghostty

      for f in $out/share/applications/*.desktop; do
        target=$(readlink -f "$f")
        rm "$f"
        sed -e "s|^Exec=${pkgs.ghostty}/bin/ghostty|Exec=$out/bin/ghostty|" \
            -e "s|^Exec=ghostty|Exec=$out/bin/ghostty|" \
            -e "s|^TryExec=.*|TryExec=$out/bin/ghostty|" \
            -e "s|^DBusActivatable=true|DBusActivatable=false|" \
            "$target" > "$f"
      done

      for f in $out/share/dbus-1/services/*.service; do
        [ -e "$f" ] || continue
        target=$(readlink -f "$f")
        rm "$f"
        sed -e "s|^Exec=.*|Exec=$out/bin/ghostty --gtk-single-instance=true --initial-window=false|" \
            -e "/^SystemdService=/d" \
            "$target" > "$f"
      done

      for f in $out/share/systemd/user/*.service $out/lib/systemd/user/*.service; do
        [ -e "$f" ] || continue
        target=$(readlink -f "$f")
        sed -e "s|^ExecStart=${pkgs.ghostty}/bin/ghostty|ExecStart=$out/bin/ghostty|"             "$target" > "$f.tmp"
        rm "$f"
        mv "$f.tmp" "$f"
      done
    '';
    meta = pkgs.ghostty.meta;
  };
in
{
  # Folders always use their normal icon; images and other files keep previews.
  environment.etc."xdg/dolphinrc".text = ''
    [PreviewSettings]
    Plugins=appimagethumbnail,audiothumbnail,blenderthumbnail,comicbookthumbnail,cursorthumbnail,djvuthumbnail,ebookthumbnail,exrthumbnail,ffmpegthumbs,fontthumbnail,gsthumbnail,imagethumbnail,jpegthumbnail,kraorathumbnail,mobithumbnail,opendocumentthumbnail,rawthumbnail,svgthumbnail,windowsexethumbnail,windowsimagethumbnail
  '';

  home-manager.sharedModules = [
    ({ lib, ... }: {
      home.activation = {
        disableDvilosFolderPreviews = lib.hm.dag.entryAfter [ "configure-plasma" "linkGeneration" ] ''
          run ${disableFolderPreviews}
        '';
      };
    })
  ];

  # Animate Crystal Dock show/hide through KWin's slidingpopups effect.
  # The overlay makes the system package and the user service use the same build.
  nixpkgs.overlays = [
    (final: prev: {
      crystal-dock = prev.crystal-dock.overrideAttrs (old: {
        patches = (old.patches or [ ]) ++ [
          ../files/crystal-dock-kwin-slide.patch
          ../files/crystal-dock-launch-cursor.patch
          ../files/crystal-dock-initial-autohide.patch
          ../files/crystal-dock-launch-feedback.patch
        ];
      });
    })
  ];

  # Graphics support (software rendering in the VM)
  hardware.graphics.enable = true;

  # Pointer and trackpad defaults for real laptops/Macs (X11 fallback;
  # Wayland defaults are applied by the Home Manager input migration)
  services.libinput = {
    enable = true;
    mouse = {
      accelSpeed = "0.6";
      naturalScrolling = false;
    };
    touchpad = {
      tapping = true;
      accelSpeed = "0.3";
      naturalScrolling = false;
      clickMethod = "buttonareas";
      disableWhileTyping = true;
      horizontalScrolling = true;
      scrollMethod = "twofinger";
    };
  };

  # Login manager (SDDM on Wayland)
  services.displayManager.sddm.enable = true;
  services.displayManager.sddm.wayland.enable = true;
  services.displayManager.sddm.theme = "dvilos";

  # KDE Plasma 6
  services.desktopManager.plasma6.enable = true;
  programs.kde-pim.enable = false;

  # Keep Plasma minimal: drop default extra apps and wallpapers, keep Dolphin and System Settings
  environment.plasma6.excludePackages = with pkgs.kdePackages; [
    elisa
    kate
    konsole
    khelpcenter
    plasma-browser-integration
    okular
    gwenview
    ark
    krdp
    discover
    print-manager
    plasma-workspace-wallpapers
    qrca
  ];

  # kwalletmanager, kinfocenter, kmenuedit and drkonqi are required Plasma packages,
  # so excludePackages cannot drop them; their launchers are hidden in home.nix.

  # No suspend/hibernate: the VM does not wake reliably from S3.
  # logind then reports suspend as unavailable, so SDDM and Plasma hide Sleep.
  systemd.targets.sleep.enable = false;
  systemd.targets.suspend.enable = false;
  systemd.targets.hibernate.enable = false;
  systemd.targets.hybrid-sleep.enable = false;
  systemd.sleep.settings.Sleep = {
    AllowSuspend = "no";
    AllowHibernation = "no";
    AllowHybridSleep = "no";
    AllowSuspendThenHibernate = "no";
  };

  # Drop the NixOS Manual launcher
  documentation.nixos.enable = false;

  # Audio
  security.rtkit.enable = true;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    pulse.enable = true;
  };

  # Fonts: Inter (similar to San Francisco) for the UI, JetBrains Mono for the terminal
  fonts.packages = with pkgs; [
    inter
    jetbrains-mono
  ];
  fonts.fontconfig = {
    enable = true;
    antialias = true;
    hinting = {
      enable = true;
      style = "slight";
    };
    subpixel.rgba = "rgb";
  };

  # Ensure Wayland, XWayland, GTK, Qt, and Electron apps all pick up dvilOS-cursors
  environment.sessionVariables = {
    XCURSOR_THEME = "dvilOS-cursors";
    XCURSOR_SIZE = "24";
  };

  # Terminal and macOS theme assets
  environment.systemPackages = with pkgs; [
    dolphinStyled
    ghosttySoftware
    fuzzel
    whitesur-kde
    whitesur-icon-theme
    whitesur-cursors
    dvilosCursors
    dvilosHourglass
    dvilosOverviewClick
    dvilosIcons
    crystal-dock
    sddmTheme
  ];
}
