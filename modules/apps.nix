{ lib, pkgs, autofirma-nix, dvilosLocal, ... }:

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
    ${virtioGpuDetection}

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
  virtioGpuDetection = import ../pkgs/virtio-gpu-detection.nix pkgs;

  # Wrap applications and their launchers with a fallback used only on virtio GPUs.
  # On real hardware the original binary runs with unchanged arguments and environment.
  wrapVirtio =
    {
      pkg,
      bins ? [ (pkg.meta.mainProgram or (lib.getName pkg)) ],
      flags ? [ ],
      env ? { },
      cliSubcommands ? [ ],
    }:
    let
      envExports = lib.concatStringsSep "\n" (
        lib.mapAttrsToList (name: value: "export ${name}=${lib.escapeShellArg value}") env
      );
      flagArgs = lib.optionalString (flags != [ ]) (lib.escapeShellArgs flags + " ");
      launcher =
        bin:
        pkgs.writeShellScript "${bin}-dvilos" ''
          ${virtioGpuDetection}

          if [ "$virtio_gpu" = 1 ] && [ "$hardware_gpu" = 0 ]; then
            ${lib.optionalString (cliSubcommands != [ ]) ''
              case "''${1-}" in
                ${lib.concatStringsSep "|" cliSubcommands})
                  exec ${pkg}/bin/${bin} "$@"
                  ;;
              esac
            ''}
            ${envExports}
            exec ${pkg}/bin/${bin} ${flagArgs}"$@"
          fi

          exec ${pkg}/bin/${bin} "$@"
        '';
    in
    pkgs.symlinkJoin {
      name = "${lib.getName pkg}-${lib.getVersion pkg}-dvilos";
      paths = [ pkg ];
      nativeBuildInputs = [ pkgs.gawk ];
      postBuild = ''
        ${lib.concatMapStringsSep "\n" (bin: ''
          rm "$out/bin/${bin}"
          ln -s ${launcher bin} "$out/bin/${bin}"
        '') bins}

        for f in "$out"/share/applications/*.desktop \
                 "$out"/share/dbus-1/services/*.service \
                 "$out"/share/systemd/user/*.service \
                 "$out"/lib/systemd/user/*.service; do
          [ -e "$f" ] || continue
          target=$(readlink -f "$f")
          awk -v out="$out" -v pkg="${pkg}" -v bins="${lib.concatStringsSep " " bins}" '
            BEGIN { n = split(bins, b, " ") }
            /^(Exec|TryExec|ExecStart)=/ {
              key = substr($0, 1, index($0, "=") - 1)
              rest = substr($0, index($0, "=") + 1)
              for (i = 1; i <= n; i++) {
                cand[1] = b[i]
                cand[2] = pkg "/bin/" b[i]
                for (j = 1; j <= 2; j++) {
                  c = cand[j]
                  if (rest == c || index(rest, c " ") == 1) {
                    print key "=" out "/bin/" b[i] substr(rest, length(c) + 1)
                    next
                  }
                  q = "\"" c "\""
                  if (rest == q || index(rest, q " ") == 1) {
                    print key "=\"" out "/bin/" b[i] "\"" substr(rest, length(q) + 1)
                    next
                  }
                }
              }
            }
            { print }
          ' "$target" > "$f.tmp"
          rm "$f"
          mv "$f.tmp" "$f"

          for bin in ${lib.escapeShellArgs bins}; do
            if grep -E "^(Exec|TryExec|ExecStart)=" "$f" | grep -Fq "${pkg}/bin/$bin"; then
              echo "Unwrapped launcher remains in $f" >&2
              exit 1
            fi
          done
        done
      '';
      meta = pkg.meta or { };
    };

  wrapVirtioChromium =
    args:
    wrapVirtio (
      args
      // {
        flags = [ "--disable-gpu" ];
        env.LIBGL_ALWAYS_SOFTWARE = "1";
      }
    );

  wrapVirtioSoftwareGL =
    args:
    wrapVirtio (
      args
      // {
        env.LIBGL_ALWAYS_SOFTWARE = "1";
      }
    );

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
  users.users.${dvilosLocal.username}.extraGroups = [ "docker" "libvirtd" ];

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
    (wrapVirtioChromium {
      pkg = google-chrome;
      bins = [
        "google-chrome"
        "google-chrome-stable"
      ];
    })


    # Development & systems
    (wrapVirtioChromium {
      pkg = code-cursor;
      # Keep Cursor's non-graphical CLI subcommands unchanged.
      cliSubcommands = [
        "agent"
        "tunnel"
        "login"
        "user"
      ];
    })

    zedWrapped
    docker-compose
    lazydocker
    # Gitnuro renders through Compose/Skia using OpenGL (GLX).
    (wrapVirtioSoftwareGL { pkg = gitnuro; })
    filezilla
    (wrapVirtioChromium { pkg = beekeeper-studio; })
    (wrapVirtioChromium { pkg = grok-bot; })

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
    (wrapVirtioChromium { pkg = motrix; })

    # Backups (Time Machine-like)
    vorta
    borgbackup

    # API clients
    (wrapVirtioChromium { pkg = postman; })

    # Media
    (wrapVirtioChromium { pkg = spotify; })
    vlc
  ];
}
