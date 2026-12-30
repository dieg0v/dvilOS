{ config, lib, pkgs, dvilosLocal, ... }:

let
  dvilosVersion = lib.strings.trim (builtins.readFile ./VERSION);
in
{
  imports = [
    ./modules/boot.nix
    ./modules/desktop.nix
    ./modules/keyboard.nix
    ./modules/apps.nix
    ./modules/extra-packages.nix
    ./modules/hardware-mac.nix
    ./modules/updater.nix
    ./modules/store.nix
    ./modules/kwiklook.nix
  ];

  # Bootloader (UEFI)
  boot.loader.systemd-boot.enable = true;
  # Hide the boot menu; press any key while powering on to show it.
  boot.loader.timeout = 0;
  boot.loader.systemd-boot.configurationLimit = 5;
  # Keep installed boot entries focused on dvilOS and its version.
  boot.loader.systemd-boot.extraInstallCommands = lib.mkIf config.boot.loader.systemd-boot.enable ''
    for entry in "${config.boot.loader.efi.efiSysMountPoint}"/loader/entries/nixos-*.conf; do
      if [ -f "$entry" ]; then
        ${pkgs.gnused}/bin/sed -i -E '/^title dvilOS /s/\(Generation ([0-9]+) dvilOS [A-Za-z]+ /\(Generation \1, dvilOS /' "$entry"
      fi
    done
  '';
  boot.loader.efi.canTouchEfiVariables = true;

  # dvilOS identity. Keep the underlying NixOS release untouched because
  # system.nixos.release and codeName are read-only.
  system.nixos = {
    distroName = "dvilOS";
    label = dvilosVersion;
    distroId = "dvilos";
    vendorName = "dvilOS";
    vendorId = "dvilos";
    extraOSReleaseArgs = {
      VERSION = dvilosVersion;
      VERSION_ID = dvilosVersion;
      PRETTY_NAME = "dvilOS ${dvilosVersion}";
      LOGO = "dvilos";
      CPE_NAME = "cpe:/o:dvilos:dvilos:${dvilosVersion}";
      HOME_URL = "https://github.com/dieg0v/dvilOS";
      VENDOR_URL = "https://github.com/dieg0v/dvilOS";
      DOCUMENTATION_URL = "https://github.com/dieg0v/dvilOS";
      SUPPORT_URL = "https://github.com/dieg0v/dvilOS/issues";
      BUG_REPORT_URL = "https://github.com/dieg0v/dvilOS/issues";
    };
    extraLSBReleaseArgs = {
      LSB_VERSION = dvilosVersion;
      DISTRIB_RELEASE = dvilosVersion;
      DISTRIB_DESCRIPTION = "dvilOS ${dvilosVersion}";
    };
  };

  environment.etc."dvilos-version".text = "${dvilosVersion}
";

  # Move dropped files directly within the same disk. Users can override this default.
  environment.etc."xdg/kdeglobals".text = ''
    [KDE]
    DndBehavior=MoveIfSameDevice
  '';

  environment.etc."xdg/kcm-about-distrorc".text = ''
    [General]
    Name=dvilOS
    Version=${dvilosVersion}
    Website=https://github.com/dieg0v/dvilOS
    LogoPath=/run/current-system/sw/share/icons/hicolor/scalable/apps/dvilos.svg
    ShowBuild=false
  '';

  # Remove the underlying NixOS codename from the public OS identity.
  environment.etc."os-release".source = lib.mkForce (pkgs.writeText "os-release" (
    lib.concatStringsSep "
" (
      lib.filter (line: !(lib.hasPrefix "VERSION_CODENAME=" line)) (
        lib.splitString "
" config.environment.etc."os-release".text
      )
    )
  ));

  # Networking
  networking.hostName = dvilosLocal.hostname;
  networking.networkmanager.enable = true;

  # Time zone, locale, and keyboard layout
  time.timeZone = dvilosLocal.timezone;
  i18n.defaultLocale = dvilosLocal.locale;
  i18n.extraLocaleSettings = {
    LC_ADDRESS = dvilosLocal.locale;
    LC_IDENTIFICATION = dvilosLocal.locale;
    LC_MEASUREMENT = dvilosLocal.locale;
    LC_MONETARY = dvilosLocal.locale;
    LC_NAME = dvilosLocal.locale;
    LC_NUMERIC = dvilosLocal.locale;
    LC_PAPER = dvilosLocal.locale;
    LC_TELEPHONE = dvilosLocal.locale;
    LC_TIME = dvilosLocal.locale;
  };
  console.keyMap = dvilosLocal.keymap;
  # Load the selected keyboard layout before the early-boot LUKS prompt.
  console.earlySetup = true;
  boot.initrd.availableKernelModules = [
    "hid_apple"
    "usbhid"
    "ehci_pci"
    "xhci_pci"
    "ohci_pci"
    "uhci_hcd"
  ];
  services.xserver.xkb = {
    layout = dvilosLocal.keymap;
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

  # Machine-local user identity comes from /etc/dvilos/local.nix (no passwords in repo).
  users.mutableUsers = true;
  users.users.${dvilosLocal.username} = {
    isNormalUser = true;
    description = dvilosLocal.fullName;
    extraGroups = [ "wheel" "networkmanager" ];
    openssh.authorizedKeys.keys = dvilosLocal.authorizedKeys;
  };
  security.sudo.wheelNeedsPassword = false;

  # Default ~/Data folder and Desktop shortcut
  systemd.tmpfiles.rules = [
    "d /home/${dvilosLocal.username}/Data 0755 ${dvilosLocal.username} users -"
    "d /home/${dvilosLocal.username}/Desktop 0755 ${dvilosLocal.username} users -"
    "L+ /home/${dvilosLocal.username}/Desktop/Data - - - - /home/${dvilosLocal.username}/Data"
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
