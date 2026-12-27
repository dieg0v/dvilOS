{ lib, pkgs, autofirma-nix, ... }:

let
  grok-bot = pkgs.callPackage ../pkgs/grok-bot.nix { };
  defaultTruststore = autofirma-nix.packages.${pkgs.stdenv.hostPlatform.system}.autofirma-truststore;
  # Avoid ShellCheck SIGILL under QEMU/UTM when writeShellApplication runs checkPhase
  createAutofirmaCert = pkgs.writeShellScript "create-autofirma-cert" ''
    export PATH="${lib.makeBinPath [ pkgs.openssl pkgs.coreutils ]}:$PATH"
    ${builtins.readFile "${autofirma-nix}/nix/autofirma/create-autofirma-cert"}
  '';

  # UTM/virtio: Venus Vulkan crashes and virgl renders Zed's text and icons incorrectly.
  # Use software rendering only for a virtio GPU; real GPUs keep Zed's native defaults.
  zedLauncher = pkgs.writeShellScript "zed-dvilos" ''
    virtio_gpu=0
    hardware_gpu=0
    for device in /sys/class/drm/card[0-9]*/device; do
      [ -e "$device" ] || continue
      vendor=
      if [ -r "$device/vendor" ]; then
        IFS= read -r vendor < "$device/vendor" || true
      fi
      driver=
      if [ -L "$device/driver" ]; then
        driver=$(${pkgs.coreutils}/bin/readlink -f "$device/driver")
        driver=''${driver##*/}
      fi
      if [ "$vendor" = "0x1af4" ] || [ "$driver" = "virtio-pci" ] || [ "$driver" = "virtio_gpu" ]; then
        virtio_gpu=1
      elif [ -n "$vendor" ]; then
        hardware_gpu=1
      fi
    done

    if [ "$virtio_gpu" = 1 ] && [ "$hardware_gpu" = 0 ]; then
      export VK_LOADER_DRIVERS_DISABLE="''${VK_LOADER_DRIVERS_DISABLE-*virtio*}"
      export ZED_ALLOW_EMULATED_GPU="''${ZED_ALLOW_EMULATED_GPU-1}"
      export LIBGL_ALWAYS_SOFTWARE="''${LIBGL_ALWAYS_SOFTWARE-1}"
    fi

    exec ${pkgs.zed-editor}/bin/zeditor "$@"
  '';

  zedWrapped = pkgs.symlinkJoin {
    name = "zed-editor-${pkgs.zed-editor.version}-dvilos";
    paths = [ pkgs.zed-editor ];
    postBuild = ''
      rm $out/bin/zeditor
      ln -s ${zedLauncher} $out/bin/zeditor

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
  users.users.diego.extraGroups = [ "docker" "libvirtd" ];

  # Virtual machines with Virt-Manager (QEMU/KVM, emulated TPM, USB redirection).
  # OVMF firmware is available by default in recent libvirtd.
  programs.virt-manager.enable = true;
  virtualisation.libvirtd = {
    enable = true;
    qemu = {
      package = pkgs.qemu_kvm;
      swtpm.enable = true;
    };
  };
  virtualisation.spiceUSBRedirection.enable = true;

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

    # Backups (Time Machine-like)
    vorta
    borgbackup

    # API clients
    postman

    # Media
    spotify
    vlc
  ];
}
