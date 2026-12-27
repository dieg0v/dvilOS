{ lib, pkgs, autofirma-nix, ... }:

let
  grok-bot = pkgs.callPackage ../pkgs/grok-bot.nix { };
  defaultTruststore = autofirma-nix.packages.${pkgs.stdenv.hostPlatform.system}.autofirma-truststore;
  # Avoid ShellCheck SIGILL under QEMU/UTM when writeShellApplication runs checkPhase
  createAutofirmaCert = pkgs.writeShellScript "create-autofirma-cert" ''
    export PATH="${lib.makeBinPath [ pkgs.openssl pkgs.coreutils ]}:$PATH"
    ${builtins.readFile "${autofirma-nix}/nix/autofirma/create-autofirma-cert"}
  '';
in
{
  # Browsers (Firefox enabled via module so autofirma-nix policies/autoconfig apply)
  programs.firefox.enable = true;

  # Spanish e-signature tools (AutoFirma + Configurador FNMT with Firefox integration)
  programs.autofirma = {
    enable = true;
    firefoxIntegration.enable = true;
    # EADTrust upstream cert URLs currently fail hash verification in autofirma-nix;
    # keep all other Spanish government CAs (FNMT-RCM, DGP/DNIe, ACCV, Izenpe, etc.).
    truststore.package = defaultTruststore.override {
      govTrustedCerts = builtins.filter
        (c: !(lib.hasInfix "eadtrust" (lib.toLower c.name)))
        defaultTruststore.govTrustedCerts;
    };
  };
  systemd.services.create-autofirma-cert.serviceConfig.ExecStart =
    lib.mkForce "${createAutofirmaCert} /etc/Autofirma";

  programs.configuradorfnmt = {
    enable = true;
    firefoxIntegration.enable = true;
  };

  # Docker daemon + user group access
  virtualisation.docker.enable = true;
  users.users.diego.extraGroups = [ "docker" ];

  environment.systemPackages = with pkgs; [
    # Browsers
    google-chrome

    # Development & systems
    code-cursor
    zed-editor
    docker-compose
    lazydocker
    gitnuro
    filezilla
    beekeeper-studio
    grok-bot

    # Communication & calendar
    telegram-desktop
    thunderbird

    # Office & utilities
    libreoffice-qt6
    hunspell
    hunspellDicts.es_ES
    kdePackages.okular
    kdePackages.gwenview
    kdePackages.kate
    kdePackages.kcalc
    kdePackages.ark

    # Downloads
    motrix
  ];
}
