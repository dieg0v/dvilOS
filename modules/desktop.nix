{ pkgs, lib, ... }:

let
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

  # Ghostty with software OpenGL: avoids EGL BadMatch on UTM virtio-gpu-gl (virgl).
  # The desktop file and D-Bus service are pointed at the wrapped binary so
  # launches from the dock, KRunner or D-Bus activation also use software GL.
  ghosttySoftware = pkgs.symlinkJoin {
    name = "ghostty-${pkgs.ghostty.version}-software-gl";
    paths = [ pkgs.ghostty ];
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      rm $out/bin/ghostty
      makeWrapper ${pkgs.ghostty}/bin/ghostty $out/bin/ghostty \
        --set LIBGL_ALWAYS_SOFTWARE 1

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
  # Default Plasma layout and wallpapers with a solid #45596e background.
  # Plain file overrides (no recompilation of KDE packages): the shell and
  # look-and-feel directories are symlinks in the system profile, so each one is
  # copied in full and only the layout script (or wallpaper image) is replaced.
  defaultDesktopLayout = pkgs.writeText "dvilos-default-desktop-layout.js" ''
    loadTemplate("org.kde.plasma.desktop.defaultPanel")

    var desktopsArray = desktopsForActivity(currentActivity());
    for (var j = 0; j < desktopsArray.length; j++) {
        desktopsArray[j].wallpaperPlugin = "org.kde.color";
        desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.color", "General"];
        desktopsArray[j].writeConfig("Color", "69,89,110");
    }
  '';

  dvilosPlasmaDefaults = lib.hiPrio (
    pkgs.runCommand "dvilos-plasma-defaults" { nativeBuildInputs = [ pkgs.imagemagick ]; } ''
      # Shell default layout (plasma-desktop)
      mkdir -p $out/share/plasma
      cp -rL ${pkgs.kdePackages.plasma-desktop}/share/plasma/shells $out/share/plasma/shells
      chmod -R u+w $out
      cp ${defaultDesktopLayout} $out/share/plasma/shells/org.kde.plasma.desktop/contents/main.js

      # Look-and-feel layouts (plasma-workspace and WhiteSur)
      mkdir -p $out/share/plasma/look-and-feel
      for d in ${pkgs.kdePackages.plasma-workspace}/share/plasma/look-and-feel/*/ ${pkgs.whitesur-kde}/share/plasma/look-and-feel/*/; do
        name=$(basename "$d")
        cp -rL "$d" $out/share/plasma/look-and-feel/$name
        chmod -R u+w $out/share/plasma/look-and-feel/$name
        layout=$out/share/plasma/look-and-feel/$name/contents/layouts/org.kde.plasma.desktop-layout.js
        if [ -e "$layout" ]; then
          cp ${defaultDesktopLayout} "$layout"
        fi
      done

      # Wallpaper pictures (Next from breeze, WhiteSur): solid #45596e
      mkdir -p $out/share/wallpapers
      for d in ${pkgs.kdePackages.breeze}/share/wallpapers/*/ ${pkgs.whitesur-kde}/share/wallpapers/*/; do
        name=$(basename "$d")
        cp -rL "$d" $out/share/wallpapers/$name
        chmod -R u+w $out/share/wallpapers/$name
      done
      find $out/share/wallpapers -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' \) | while read -r f; do
        case "$f" in
          *.png|*.PNG) magick -size 64x64 xc:'#45596e' PNG24:"$f" ;;
          *) magick -size 64x64 xc:'#45596e' "$f" ;;
        esac
      done
    ''
  );

in
{
  # Graphics support (software rendering in the VM)
  hardware.graphics.enable = true;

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
    spectacle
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

  # Terminal and macOS theme assets
  environment.systemPackages = with pkgs; [
    ghosttySoftware
    whitesur-kde
    whitesur-icon-theme
    whitesur-cursors
    sddmTheme
    dvilosPlasmaDefaults
  ];
}
