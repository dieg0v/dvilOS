{ pkgs, ... }:

{
  # Graphics support (software rendering in the VM)
  hardware.graphics.enable = true;

  # Login manager (SDDM on Wayland)
  services.displayManager.sddm.enable = true;
  services.displayManager.sddm.wayland.enable = true;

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
  ];
}
