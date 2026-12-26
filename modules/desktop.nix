{ pkgs, ... }:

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
  ];

  # Audio
  security.rtkit.enable = true;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    pulse.enable = true;
  };

  # Terminal and macOS theme assets
  environment.systemPackages = with pkgs; [
    ghostty
    whitesur-kde
    whitesur-icon-theme
    whitesur-cursors
    sddmTheme
  ];
}
