{ lib, pkgs, autofirma-nix, ... }:

let
  grok-bot = pkgs.callPackage ../pkgs/grok-bot.nix { };
  defaultTruststore = autofirma-nix.packages.${pkgs.stdenv.hostPlatform.system}.autofirma-truststore;
  # Avoid ShellCheck SIGILL under QEMU/UTM when writeShellApplication runs checkPhase
  createAutofirmaCert = pkgs.writeShellScript "create-autofirma-cert" ''
    export PATH="${lib.makeBinPath [ pkgs.openssl pkgs.coreutils ]}:$PATH"
    ${builtins.readFile "${autofirma-nix}/nix/autofirma/create-autofirma-cert"}
  '';

  # Skip Mesa's Virtio-GPU Venus Vulkan ICD (crashes with SIGABRT under QEMU/UTM)
  # so Zed uses virgl (OpenGL ES) in VMs while keeping native Vulkan on real GPUs.
  # ZED_ALLOW_EMULATED_GPU=1 permits llvmpipe fallback only when no hardware/virgl GPU exists.
  zedWrapped = pkgs.symlinkJoin {
    name = "zed-editor-${pkgs.zed-editor.version}-dvilos";
    paths = [ pkgs.zed-editor ];
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      rm $out/bin/zeditor
      makeWrapper ${pkgs.zed-editor}/bin/zeditor $out/bin/zeditor \
        --set-default VK_LOADER_DRIVERS_DISABLE "*virtio*" \
        --set-default ZED_ALLOW_EMULATED_GPU "1"

      for f in $out/share/applications/*.desktop; do
        [ -e "$f" ] || continue
        target=$(readlink -f "$f")
        rm "$f"
        sed -e "s|^Exec=zeditor|Exec=$out/bin/zeditor|" \
            -e "s|^TryExec=zeditor|TryExec=$out/bin/zeditor|" \
            "$target" > "$f"
      done
    '';
    meta = pkgs.zed-editor.meta;
  };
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
    zedWrapped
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
