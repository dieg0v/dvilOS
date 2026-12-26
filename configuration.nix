{ config, pkgs, ... }:

{
  imports = [
    ./hardware-configuration.nix
  ];

  # Bootloader (UEFI)
  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;

  # Networking
  networking.hostName = "dvilos";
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
    extraGroups = [ "wheel" "networkmanager" ];
    openssh.authorizedKeys.keys = [
      "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQClbjgYZgKYFMu5ce0F0r9+LRYQarpGemE6Dt5b4Hq0KkH+MimzKPRnJAKdBkUot12d064bKAuSldNeXDrIHy4QEe/IuRgr3JDS5GfaODZwFMRtuUP8SMX82wBYhfTK8h7ghHybIosHMSqZ5nZay+VvKwEUGf2oNdbRlYx5hBlF72tIwfgOtFY9puiNnbMGKjcaAjDKOjs8vYvc1tOOLAsbfl/sSW00zL73PVMgKojmkp52tP4TpShbk6I5UD8JP3MZe1lJVBjUOucIBKKcep7FlDGkwvb/ylGhWKqwDB9ScURDtFN/CjFV3V/ggmuxkdcG0s/EdZ8c9YkDQ5S054OcVi8m44IknWB1LbBLZCBeOHMOM1zAoBZfC71o6BwL6A9arrxbq/Ak/BDhclvbzr3d0YxYCT3QxgZpmn27gz7EDxPIzCSCwlgtoB2MtktKFYoPmwye0MQxRBUvsGi8nQWrs4o7B4m6r81GZfRaAEDV/N9hisZU0tEzIca3pm9/1ts= diego@MacBookPro.local"
      "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQD6piASRuM3h/vkI9K0YWlijdV7CISR6hAIr6DLuw4GOWN6EpSa3QBQISrvnUPhy5uueb5Lgo90mOiW3WBsD2ksQA4PF4Q3Ej9CLa5rrbE6rUpeYSAxTOBPTYwKQwhVP6huZpXfIX4ZE++084u2+decg4HCWeidgWRM5FyX8Yo2P8xATCKDmmchGHAbTIh75iiTsy5QiNUZB0xUeXkqmBievgKhayBLoP4IrBib9unFlOLKQV7BADFCDdZxHD3WW9uuHzZW3H4UOGm7Rd8P8PRxN7p5eeerCAZc+y5CAkHyU5DC0u7Fm0kEdUMKICUAOuDW6nYm9k9rfLBvpS9cOt6f gitlab"
    ];
  };
  security.sudo.wheelNeedsPassword = false;

  # Base packages
  environment.systemPackages = with pkgs; [
    git
    vim
    neovim
    curl
    wget
    htop
    tmux
    tree
  ];

  system.stateVersion = "26.11";
}
