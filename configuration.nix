{ config, lib, pkgs, ... }:

{
  imports = [
    ./hardware-configuration.nix
    ./modules/desktop.nix
    ./modules/keyboard.nix
    ./modules/apps.nix
    ./modules/hardware-mac.nix
  ];

  # Bootloader (UEFI)
  boot.loader.systemd-boot.enable = true;
  boot.loader.systemd-boot.configurationLimit = 5;
  boot.loader.efi.canTouchEfiVariables = true;

  # dvilOS identity. Keep the underlying NixOS release untouched because
  # system.nixos.release and codeName are read-only.
  system.nixos = {
    distroName = "dvilOS";
    distroId = "dvilos";
    vendorName = "dvilOS";
    vendorId = "dvilos";
    extraOSReleaseArgs = {
      VERSION = "0.1.0";
      VERSION_ID = "0.1.0";
      PRETTY_NAME = "dvilOS 0.1.0";
      CPE_NAME = "cpe:/o:dvilos:dvilos:0.1.0";
      HOME_URL = "https://github.com/dieg0v/dvilOS";
      VENDOR_URL = "https://github.com/dieg0v/dvilOS";
      DOCUMENTATION_URL = "https://github.com/dieg0v/dvilOS";
      SUPPORT_URL = "https://github.com/dieg0v/dvilOS/issues";
      BUG_REPORT_URL = "https://github.com/dieg0v/dvilOS/issues";
    };
    extraLSBReleaseArgs = {
      LSB_VERSION = "0.1.0";
      DISTRIB_RELEASE = "0.1.0";
      DISTRIB_DESCRIPTION = "dvilOS 0.1.0";
    };
  };

  environment.etc."xdg/kcm-about-distrorc".text = ''
    [General]
    Name=dvilOS
    Version=0.1.0
    Website=https://github.com/dieg0v/dvilOS
    ShowBuild=false
  '';

  # Remove the underlying NixOS codename from the public OS identity.
  environment.etc."os-release".source = lib.mkForce (pkgs.writeText "os-release" (
    lib.concatStringsSep "\n" (
      lib.filter (line: !(lib.hasPrefix "VERSION_CODENAME=" line)) (
        lib.splitString "\n" config.environment.etc."os-release".text
      )
    )
  ));

  # Networking
  networking.hostName = "dvilOS";
  networking.networkmanager.enable = true;

  # Time zone and Spanish locale
  time.timeZone = "Europe/Madrid";
  i18n.defaultLocale = "es_ES.UTF-8";
  i18n.extraLocaleSettings = {
    LC_ADDRESS = "es_ES.UTF-8";
    LC_IDENTIFICATION = "es_ES.UTF-8";
    LC_MEASUREMENT = "es_ES.UTF-8";
    LC_MONETARY = "es_ES.UTF-8";
    LC_NAME = "es_ES.UTF-8";
    LC_NUMERIC = "es_ES.UTF-8";
    LC_PAPER = "es_ES.UTF-8";
    LC_TELEPHONE = "es_ES.UTF-8";
    LC_TIME = "es_ES.UTF-8";
  };
  console.keyMap = "es";
  services.xserver.xkb = {
    layout = "es";
    variant = "";
  };

  # Nix settings
  # Automatically clean old NixOS generations and free store space
  nix.gc = {
    automatic = true;
    dates = "weekly";
    options = "--delete-older-than 14d";
  };

  nix.settings.experimental-features = [ "nix-command" "flakes" ];
  nixpkgs.config.allowUnfree = true;

  # Services
  services.openssh.enable = true;
  services.qemuGuest.enable = true;
  services.spice-vdagentd.enable = true;

  # Compressed swap in RAM
  zramSwap.enable = true;

  # User
  users.users.diego = {
    isNormalUser = true;
    description = "Diego";
    initialPassword = "diego";
    extraGroups = [ "wheel" "networkmanager" ];
    openssh.authorizedKeys.keys = [
      "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQClbjgYZgKYFMu5ce0F0r9+LRYQarpGemE6Dt5b4Hq0KkH+MimzKPRnJAKdBkUot12d064bKAuSldNeXDrIHy4QEe/IuRgr3JDS5GfaODZwFMRtuUP8SMX82wBYhfTK8h7ghHybIosHMSqZ5nZay+VvKwEUGf2oNdbRlYx5hBlF72tIwfgOtFY9puiNnbMGKjcaAjDKOjs8vYvc1tOOLAsbfl/sSW00zL73PVMgKojmkp52tP4TpShbk6I5UD8JP3MZe1lJVBjUOucIBKKcep7FlDGkwvb/ylGhWKqwDB9ScURDtFN/CjFV3V/ggmuxkdcG0s/EdZ8c9YkDQ5S054OcVi8m44IknWB1LbBLZCBeOHMOM1zAoBZfC71o6BwL6A9arrxbq/Ak/BDhclvbzr3d0YxYCT3QxgZpmn27gz7EDxPIzCSCwlgtoB2MtktKFYoPmwye0MQxRBUvsGi8nQWrs4o7B4m6r81GZfRaAEDV/N9hisZU0tEzIca3pm9/1ts= diego@MacBookPro.local"
    ];
  };
  security.sudo.wheelNeedsPassword = false;

  # Default ~/Data folder and Desktop shortcut
  systemd.tmpfiles.rules = [
    "d /home/diego/Data 0755 diego users -"
    "d /home/diego/Escritorio 0755 diego users -"
    "L+ /home/diego/Escritorio/Data - - - - /home/diego/Data"
  ];

  # Base packages
  environment.systemPackages = with pkgs; [
    git
    vim
    curl
    wget
    htop
    tmux
    tree
  ];

  system.stateVersion = "26.11";
}
