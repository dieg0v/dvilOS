{
  description = "dvilOS - NixOS Flake configuration";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    plasma-manager = {
      url = "github:nix-community/plasma-manager";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.home-manager.follows = "home-manager";
    };

    xremap-flake = {
      url = "github:xremap/nix-flake";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    autofirma-nix.url = "github:nix-community/autofirma-nix";
  };

  outputs = { self, nixpkgs, home-manager, plasma-manager, xremap-flake, autofirma-nix, ... }:
  let
    defaultLocal = {
      hostname = "dvilOS";
      username = "user";
      fullName = "User";
      authorizedKeys = [ ];
      timezone = "Europe/Madrid";
      locale = "es_ES.UTF-8";
      keymap = "es";
    };

    localPath = /etc/dvilos/local.nix;
    dvilosLocal = defaultLocal // (
      if builtins.pathExists localPath then import localPath else { }
    );

    appsPinsPath = /etc/dvilos/apps-pins.json;
    dvilosAppsPins =
      if builtins.pathExists appsPinsPath
      then builtins.fromJSON (builtins.readFile appsPinsPath)
      else { };
    baseNixpkgsRev = nixpkgs.rev or null;

    hardwarePath = /etc/dvilos/hardware-configuration.nix;
    hardwareModule =
      if builtins.pathExists hardwarePath
      then hardwarePath
      else ./hardware-configuration.nix;
    liveLocal = defaultLocal // {
      hostname = "dvilOS";
      username = "dvilos";
      fullName = "dvilOS Live";
      authorizedKeys = [ ];
    };
  dvilosIso = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      specialArgs = {
        dvilosLocal = liveLocal;
        dvilosAppsPins = { };
        inherit baseNixpkgsRev;
      };
      modules = [
        ./configuration.nix
        ./modules/iso.nix
        xremap-flake.nixosModules.default
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.backupFileExtension = "backup";
          home-manager.extraSpecialArgs = { dvilosLocal = liveLocal; };
          home-manager.sharedModules = [ plasma-manager.homeModules.plasma-manager ];
          home-manager.users.dvilos = import ./home.nix;
        }
      ];
    };

  # nixpkgs writes "terminal_output console" into every GRUB menu entry of the
  # ISO and has no option to change it. That switches GRUB away from the
  # graphical theme and shows its empty terminal box while the kernel loads.
  # Patch the built ISO in place instead of vendoring nixpkgs' iso-image.nix.
  # The same pass hides the GRUB and syslinux menus (hold Esc to show them).
  # The replacement has the same byte length, so the boot records stay intact.
  patchIsoGrub =
    iso:
    dvilosIso.pkgs.runCommand "dvilos-iso-grub-graphics"
      { nativeBuildInputs = [ dvilosIso.pkgs.python3 ]; }
      ''
      mkdir -p $out/iso $out/nix-support
      iso=$(echo ${iso}/iso/*.iso)
      name=$(basename "$iso")
      cp "$iso" "$out/iso/$name"
      chmod u+w "$out/iso/$name"
      python3 ${./files/boot/patch-iso-grub.py} "$out/iso/$name"
      if [ -d ${iso}/nix-support ]; then
        cp -r ${iso}/nix-support/. $out/nix-support/
        chmod -R u+w $out/nix-support
        substituteInPlace $out/nix-support/hydra-build-products \
          --replace-quiet "$(dirname "$iso")" "$out/iso"
      fi
    '';

  in
  {
    nixosConfigurations.dvilOS = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      specialArgs = { inherit autofirma-nix dvilosLocal dvilosAppsPins baseNixpkgsRev; };
      modules = [
        hardwareModule
        ./configuration.nix
        xremap-flake.nixosModules.default
        autofirma-nix.nixosModules.default
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.backupFileExtension = "backup";
          home-manager.extraSpecialArgs = { inherit dvilosLocal; };
          home-manager.sharedModules = [ plasma-manager.homeModules.plasma-manager ];
          home-manager.users.${dvilosLocal.username} = import ./home.nix;
        }
      ];
    };
    # Same configuration, but with the ISO's GRUB kept in graphics mode and
    # its boot menus hidden.
    nixosConfigurations.dvilOS-iso = dvilosIso.extendModules {
      modules = [
        {
          system.build.isoImage = nixpkgs.lib.mkForce (patchIsoGrub dvilosIso.config.system.build.isoImage);
        }
      ];
    };
  };
}
